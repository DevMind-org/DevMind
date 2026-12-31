"""Heavy libraries are imported only on a real inference request."""

from contextlib import nullcontext
import hashlib
import json
import os
import time

from .config import ADAPTERS, BASE_ROUTES, REGISTRY, TEST_SPEC, adapter_key, weights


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

    def generate(self, adapter, prompt, metrics, *, devops_task=None):
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        base = REGISTRY["base_model"]
        defaults = TEST_SPEC["inference_defaults"]
        use_adapter = adapter not in BASE_ROUTES
        key = adapter_key(adapter)
        # Keep the backbone usable before the first LoRA load and during base-only calls.
        if self.model is None:
            self.tokenizer = AutoTokenizer.from_pretrained(base, revision=REGISTRY["base_revision"])
            self.model = AutoModelForCausalLM.from_pretrained(
                base,
                revision=REGISTRY["base_revision"],
                device_map=defaults["single_gpu_device_map"],
            ).eval()
        if use_adapter:
            spec = ADAPTERS[key]
            if not isinstance(self.model, PeftModel) or key not in self.model.peft_config:
                directory = weights(key)
                digest = hashlib.sha256(
                    (directory / "adapter_model.safetensors").read_bytes()
                ).hexdigest()
                if digest != spec["sha256"]:
                    raise ValueError("Adapter integrity failure")
                config = json.loads((directory / "adapter_config.json").read_text())
                if (
                    config["r"] != spec["r"]
                    or config["lora_alpha"] != spec["lora_alpha"]
                    or config["base_model_name_or_path"] != base
                    or spec["base_model"] != base
                ):
                    raise RuntimeError(f"Incompatible adapter config for {adapter}")
                if isinstance(self.model, PeftModel):
                    self.model.load_adapter(directory, adapter_name=key)
                else:
                    self.model = PeftModel.from_pretrained(
                        self.model, directory, adapter_name=key
                    ).eval()
            self.model.set_adapter(key)
            self.model.eval()
            system_prompt = (
                spec["system_prompts"][devops_task]
                if adapter == "devops_v1"
                else spec["system_prompt"]
            )
        elif adapter == "t2":
            system_prompt = ADAPTERS[key]["system_prompt"]
        elif adapter == "base_docs":
            system_prompt = "Write concise usage documentation grounded only in the supplied code. Return plain text."
        elif adapter == "base_review":
            system_prompt = "Review this code. Return concise findings with locations and suggested improvements in plain text."
        else:
            system_prompt = ADAPTERS["devops_v1"]["system_prompts"]["dockerfile"]
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]
        ids = self.tokenizer.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=False,
        ).to(self.model.device)
        metrics["model"] = base
        metrics["revision"] = REGISTRY["base_revision"]
        metrics["adapter_sha256"] = ADAPTERS[key]["sha256"] if use_adapter else None
        metrics["prompt_sha256"] = hashlib.sha256(json.dumps(messages).encode()).hexdigest()
        metrics["tokens_in"] = ids.shape[1]
        limit = defaults["max_new_tokens"].get(
            "t2" if adapter == "t2_v4" else key, 512 if adapter.startswith("stage") else 1024
        )
        limit = min(limit, int(os.getenv("SLM_OUTPUT_LIMIT", "4096")))
        if ids.shape[1] + limit > self.model.config.max_position_embeddings:
            raise ValueError("Input exceeds the model context window")
        stop = defaults["eos_token_ids"]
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
            float(os.getenv("T2_REPETITION_PENALTY", "1.08")) if key in {"t2", "t2_v4"} else 1.0
        )
        mode = (
            self.model.disable_adapter()
            if not use_adapter and isinstance(self.model, PeftModel)
            else nullcontext()
        )
        with mode, torch.inference_mode():
            generated = self.model.generate(
                ids,
                attention_mask=torch.ones_like(ids),
                do_sample=defaults["do_sample"],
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
