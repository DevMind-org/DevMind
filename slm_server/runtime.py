"""Heavy libraries are imported only on a real inference request."""

import json
import os
import time

from .config import ADAPTERS, REGISTRY, weights


class Guard:
    def __init__(self):
        self.classifier = None

    def blocked(self, text):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        if self.classifier is None:
            primary = "meta-llama/Llama-Prompt-Guard-2-86M"
            fallback = "protectai/deberta-v3-base-prompt-injection-v2"
            for model in (primary, fallback):
                try:
                    tokenizer = AutoTokenizer.from_pretrained(model)
                    classifier = (
                        AutoModelForSequenceClassification.from_pretrained(model).cpu().eval()
                    )
                except OSError:
                    if model == fallback:
                        raise
                    continue
                self.tokenizer, self.classifier = tokenizer, classifier
                break
        chunks = self.tokenizer(
            text,
            truncation=True,
            max_length=512,
            stride=64,
            return_overflowing_tokens=True,
            padding=True,
            return_tensors="pt",
        )
        chunks.pop("overflow_to_sample_mapping", None)
        with torch.inference_mode():
            for start in range(0, len(chunks["input_ids"]), 4):
                batch = {key: value[start : start + 4] for key, value in chunks.items()}
                if self.classifier(**batch).logits.argmax(dim=-1).ne(0).any().item():
                    return True
        return False


class Runtime:
    def __init__(self):
        self.model = None

    def generate(self, adapter, prompt, metrics):
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        directory = weights(adapter)
        config = json.loads((directory / "adapter_config.json").read_text())
        base = REGISTRY["base_model"]
        if config["r"] != REGISTRY["rank"] or config["base_model_name_or_path"] != base:
            raise RuntimeError(f"Incompatible adapter config for {adapter}")
        if self.model is None:
            self.tokenizer = AutoTokenizer.from_pretrained(base)
            backbone = AutoModelForCausalLM.from_pretrained(base, device_map={"": 0})
            self.model = PeftModel.from_pretrained(backbone, directory, adapter_name=adapter).eval()
        elif adapter not in self.model.peft_config:
            self.model.load_adapter(directory, adapter_name=adapter)
        self.model.set_adapter(adapter)
        messages = [
            {"role": "system", "content": ADAPTERS[adapter]["system_prompt"]},
            {"role": "user", "content": prompt},
        ]
        ids = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_tensors="pt"
        ).to(self.model.device)
        metrics["tokens_in"] = ids.shape[1]
        limit = 512 if adapter.startswith("stage") else 1024
        if ids.shape[1] + limit > self.model.config.max_position_embeddings:
            raise ValueError("Input exceeds the model context window")
        stop = {self.tokenizer.eos_token_id, self.tokenizer.convert_tokens_to_ids("<|im_end|>")}
        stop.discard(None)
        start = time.perf_counter()

        class Timer:
            prompt_seen = False

            def put(self, _tokens):
                if self.prompt_seen and metrics["ttft_s"] is None:
                    metrics["ttft_s"] = time.perf_counter() - start
                self.prompt_seen = True

            def end(self):
                pass

        penalty = (
            float(os.getenv("T2_REPETITION_PENALTY", "1.08")) if adapter in {"t2", "t2_v4"} else 1.0
        )
        with torch.inference_mode():
            generated = self.model.generate(
                ids,
                attention_mask=torch.ones_like(ids),
                do_sample=False,
                max_new_tokens=limit,
                eos_token_id=list(stop),
                pad_token_id=self.tokenizer.eos_token_id,
                repetition_penalty=penalty,
                streamer=Timer(),
            )
        output = generated[0, ids.shape[1] :]
        metrics.update(
            tokens_out=len(output),
            truncated=len(output) == limit and int(output[-1]) not in stop,
            vram_gb=torch.cuda.memory_allocated() / 1024**3,
        )
        return self.tokenizer.decode(output, skip_special_tokens=True)
