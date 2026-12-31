"""Run serially on a single GPU. No evaluation code runs in the model process."""

import argparse
import hashlib
import json
import os
import platform
import sys
import threading
import time
from pathlib import Path

import psutil
import requests
from evaluation.tasks import TASKS, SYSTEM, SEEDS, prompt

SMALL = "Qwen/Qwen2.5-Coder-0.5B-Instruct"
LARGE = "unsloth/Qwen2.5-Coder-3B-Instruct-bnb-4bit"
REVS = {
    SMALL: "ea3f2471cf1b1f0db85067f1ef93848e38e88c25",
    LARGE: "84f4805873850233fe5b2b156d3e3435425b4098",
}
OUT = Path(os.getenv("DEVMIND_STUDY_OUT", "evaluation/results"))
CALIBRATION = Path(os.getenv("DEVMIND_STUDY_ADAPTER", ".devmind/calibration"))
URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434") + "/api"
SUB = ["generate", "complete", "refactor", "tests"]
LIMIT = 104


class Meter:
    def __init__(self):
        import pynvml as nv

        nv.nvmlInit()
        self.gpu = nv.nvmlDeviceGetHandleByIndex(0)
        self.nv = nv
        self.device = nv.nvmlDeviceGetName(self.gpu)
        self.proc = psutil.Process()

    def begin(self):
        self.samples = []
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.poll, daemon=True)
        self.thread.start()

    def poll(self):
        while True:
            self.samples.append(
                (
                    time.perf_counter(),
                    self.nv.nvmlDeviceGetPowerUsage(self.gpu) / 1000,
                    self.nv.nvmlDeviceGetMemoryInfo(self.gpu).used,
                    self.proc.memory_info().rss,
                )
            )
            if self.stop.wait(0.1):
                break

    def finish(self):
        self.stop.set()
        self.thread.join()
        s = self.samples
        return dict(
            device=self.device,
            gpu_mib=max(i[2] for i in s) / 2**20,
            rss_mib=max(i[3] for i in s) / 2**20,
            samples=len(s),
            joules=sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(s, s[1:]))
            if len(s) > 1
            else None,
        )


def hf(model, bits, meter):
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    import peft
    import bitsandbytes as bnb

    tokenizer = AutoTokenizer.from_pretrained(model, revision=REVS[model], padding_side="left")
    kw = {}
    if model == SMALL and bits != 16:
        kw["quantization_config"] = BitsAndBytesConfig(
            load_in_8bit=bits == 8,
            load_in_4bit=bits == 4,
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_quant_type="nf4",
        )
    net = AutoModelForCausalLM.from_pretrained(
        model,
        revision=REVS[model],
        dtype=torch.float16,
        device_map={"": 0},
        attn_implementation="sdpa",
        **kw,
    ).eval()
    metadata = dict(
        model=model,
        revision=REVS[model],
        bits=bits,
        torch=torch.__version__,
        transformers=transformers.__version__,
        peft=peft.__version__,
        bnb=bnb.__version__,
        cuda=torch.version.cuda,
        linear4=sum(isinstance(m, bnb.nn.Linear4bit) for m in net.modules()),
        linear8=sum(isinstance(m, bnb.nn.Linear8bitLt) for m in net.modules()),
    )
    if bits != 16:
        assert metadata[f"linear{bits}"] > 0
    adapter = {}

    def load(name):
        nonlocal net, adapter
        from slm_server.config import weights, ADAPTERS

        path = CALIBRATION if name == "calibration" else weights(name)
        expected = (
            json.loads((OUT / "training.json").read_text())
            if name == "calibration"
            else ADAPTERS[name]
        )
        digest = hashlib.sha256((path / "adapter_model.safetensors").read_bytes()).hexdigest()
        assert digest == expected["sha256"]
        net = peft.PeftModel.from_pretrained(net, path, adapter_name=name).eval()
        net.set_adapter(name)
        adapter = dict(adapter=name, sha256=digest)

    def infer(system, user, seed, variant, limit=LIMIT):
        msgs = [dict(role="system", content=system), dict(role="user", content=user)]
        ids = tokenizer.apply_chat_template(
            msgs, add_generation_prompt=True, return_tensors="pt", return_dict=False
        ).to("cuda")
        batch = 2 if variant == "batch" else 1
        ids = ids.repeat(batch, 1)
        torch.manual_seed(seed)
        timing = []

        class Timer:
            def put(self, _):
                timing.append(time.perf_counter())

            def end(self):
                pass

        hooks = []
        called = set()
        if adapter:
            for layer in net.modules():
                if isinstance(layer, peft.tuners.lora.LoraLayer):
                    hooks.append(
                        layer.lora_B[adapter["adapter"]].register_forward_hook(
                            lambda m, *args: called.add(id(m))
                        )
                    )
        net.set_attn_implementation("eager" if variant == "eager" else "sdpa")
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        meter.begin()
        start = time.perf_counter()
        with torch.inference_mode():
            out = net.generate(
                ids,
                attention_mask=torch.ones_like(ids),
                use_cache=variant != "no_cache",
                max_new_tokens=limit,
                do_sample=True,
                temperature=0.35,
                top_p=0.9,
                top_k=40,
                pad_token_id=tokenizer.eos_token_id,
                streamer=Timer(),
            )
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        stats = meter.finish()
        for hook in hooks:
            hook.remove()
        if adapter:
            assert len(called) == len(hooks) > 0
        output = out[:, ids.shape[1] :]
        return dict(
            **metadata,
            **adapter,
            **stats,
            enabled_lora_layers=len(called),
            seconds=elapsed,
            ttft=timing[1] - start,
            tokens_in=ids.numel(),
            tokens_out=output.numel(),
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
            responses=tokenizer.batch_decode(output, skip_special_tokens=True),
        )

    return infer, load


def ollama(model, meter):
    rev = next(
        i["digest"]
        for i in requests.get(URL + "/tags", timeout=10).json()["models"]
        if i["name"] == model
    )
    version = requests.get(URL + "/version", timeout=10).json()["version"]

    def infer(system, user, seed, variant, limit=LIMIT):
        data = dict(
            model=model,
            messages=[dict(role="system", content=system), dict(role="user", content=user)],
            stream=True,
            options=dict(
                temperature=0.35, seed=seed, top_p=0.9, top_k=40, num_predict=limit, num_ctx=2048
            ),
        )
        meter.begin()
        start = time.perf_counter()
        answer = ""
        ttft = None
        try:
            with requests.post(URL + "/chat", json=data, stream=True, timeout=180) as res:
                if not res.ok:
                    raise RuntimeError(res.text[:350])
                for line in res.iter_lines(chunk_size=1):
                    item = json.loads(line)
                    if "error" in item:
                        raise RuntimeError(item["error"])
                    token = item["message"]["content"]
                    if token and ttft is None:
                        ttft = time.perf_counter() - start
                    answer += token
            elapsed = time.perf_counter() - start
        finally:
            stats = meter.finish()
        workers = [
            p
            for p in psutil.process_iter(["name", "memory_info"], ad_value=None)
            if "ollama" in str(p.info["name"]).lower() and p.info["memory_info"]
        ]
        return dict(
            model=model,
            revision=rev,
            ollama=version,
            **stats,
            seconds=elapsed,
            ttft=ttft,
            ollama_rss_mib=sum(p.info["memory_info"].rss for p in workers) / 2**20,
            tokens_in=item["prompt_eval_count"],
            tokens_out=item["eval_count"],
            responses=[answer],
        )

    return infer


def run(group):
    meter = Meter()
    OUT.mkdir(exist_ok=True)
    path = OUT / (group + ".jsonl")
    seen = (
        {
            (x["variant"], x["task"], x["seed"])
            for x in map(json.loads, path.read_text().splitlines())
        }
        if path.exists()
        else set()
    )

    def call(variant, task, seed, system=SYSTEM, user=None, review=False):
        if (variant, task, seed) in seen:
            return
        user = user or prompt(task, variant)
        result = infer(system, user, seed, variant)
        if review:
            second = infer(
                system,
                user
                + "\nCandidate from developer:\n"
                + result["responses"][0]
                + "\nReview it against the specification. Return only the final corrected code.",
                seed,
                variant,
            )
            result = dict(second, trajectory=[result, second])
        row = dict(
            variant=variant,
            task=task,
            seed=seed,
            system=system,
            prompt=user,
            dataset="devmind-heldout-v1",
            python=sys.version.split()[0],
            os=platform.system(),
            **result,
        )
        with path.open("a", encoding="utf8") as f:
            print(json.dumps(row), file=f)
        print(group, task, seed, variant, round(result["seconds"], 2), flush=True)

    if group in ("phi", "llama", "general"):
        model = {"phi": "phi4-mini:latest", "llama": "llama3.2:1b", "general": "qwen2.5:7b"}[group]
        infer = ollama(model, meter)
        infer(SYSTEM, "Say OK", 1, "warm", 4)
        for task in TASKS:
            for seed in SEEDS:
                call("compact", task, seed)
        requests.post(URL + "/generate", json={"model": model, "keep_alive": 0}, timeout=30)
        return
    model = LARGE if group == "team" else SMALL
    infer, load = hf(
        model,
        4 if group in ("team", "calibration") else 16 if group == "fp16" else int(group),
        meter,
    )
    infer(SYSTEM, "Say OK", 1, "warm", 4)
    if group == "calibration":
        load("calibration")
        for task in TASKS:
            if task in ("sql", "safe_sql", "bounds", "safe_bounds"):
                for seed in SEEDS:
                    call("compact", task, seed)
        return
    if group == "team":
        from slm_server.config import ADAPTERS

        for variant in ("base", "t2_ft"):
            if variant == "t2_ft":
                load("t2")
            for seed in SEEDS:
                for task, code in [
                    ("tests", TASKS["tests"]),
                    (
                        "tests2",
                        "Write pytest tests for from fee import fee. Cover both branches.\ndef fee(n): return 2 if n<5 else 0",
                    ),
                ]:
                    call(variant, task, seed, ADAPTERS["t2"]["system_prompt"], code)
        return
    for task in TASKS:
        for seed in SEEDS:
            call("compact", task, seed)
    if group == "16":
        for variant in ["standard", "full", "review", "batch", "no_cache", "eager"]:
            for task in SUB:
                for seed in SEEDS:
                    call(variant, task, seed, review=variant == "review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "groups", nargs="*", default=["16", "8", "4", "team", "phi", "llama", "general"]
    )
    for group in parser.parse_args().groups:
        if group == "train":
            from evaluation.train import train

            train()
        else:
            run(group)
