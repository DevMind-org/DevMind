"""Convert DevMind's verified Qwen2 LoRA pairs offline, without torch or a model download."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import gguf
import numpy as np
import yaml
from safetensors import safe_open

from fetch_adapters import CONFIG, MANIFEST, ROOT, WEIGHTS, check_space, verify


def convert(source, spec, target, shapes, names):
    verify(source, spec)
    config = json.loads((source / CONFIG).read_text(encoding="utf8"))
    if (
        any(
            config.get(key)
            for key in (
                "use_rslora",
                "use_dora",
                "rank_pattern",
                "alpha_pattern",
                "fan_in_fan_out",
                "modules_to_save",
                "lora_bias",
                "alora_invocation_tokens",
            )
        )
        or config.get("bias") != "none"
    ):
        raise ValueError("Only plain LoRA with uniform rank and alpha is supported")
    rank, alpha = spec["r"], spec["lora_alpha"]
    writer = gguf.GGUFWriter(target, "qwen2")
    writer.add_type(gguf.GGUFType.ADAPTER)
    writer.add_string(gguf.Keys.Adapter.TYPE, "lora")
    writer.add_float32(gguf.Keys.Adapter.LORA_ALPHA, alpha)
    writer.add_name(f"DevMind {source.name} — converted to FP16 LoRA, Built with Qwen")
    seen = {}
    with safe_open(source / WEIGHTS, framework="numpy") as src:
        for key in src.keys():
            prefix, sep, part = key.removeprefix("base_model.model.").partition(".lora_")
            if not sep or part not in ("A.weight", "B.weight"):
                raise ValueError(f"Unexpected LoRA parameter {key}")
            base = names.get_name(prefix + ".weight", try_suffixes=(".weight",))
            if base not in shapes or not base.startswith("blk."):
                raise ValueError(f"Unknown base layer {prefix}")
            dim_in, dim_out = shapes[base]
            expected = (rank, dim_in) if part == "A.weight" else (dim_out, rank)
            tensor = src.get_tensor(key).astype(np.float16)
            if tensor.shape != expected or not np.isfinite(tensor).all():
                raise ValueError(f"Invalid tensor {key}")
            name = base + ".lora_" + part[0].lower()
            writer.add_tensor(name, tensor)
            seen[name] = hashlib.sha256(tensor).digest()
    if len(seen) != 36 * 7 * 2 or any(
        name[:-1] + half not in seen for name in seen for half in ("a", "b")
    ):
        raise ValueError("Expected paired LoRAs on seven projections per layer")
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()

    # Check the actual on-disk alpha, every rank and every converted value.
    check = gguf.GGUFReader(target)
    actual = check.get_field(gguf.Keys.Adapter.LORA_ALPHA).contents()
    if actual != alpha or len(check.tensors) != len(seen):
        raise ValueError("LoRA header mismatch")
    for t in check.tensors:
        if (
            t.data.shape[0 if t.name.endswith(".lora_a") else 1] != rank
            or hashlib.sha256(t.data).digest() != seen[t.name]
        ):
            raise ValueError(f"Bad round trip for {t.name}")
    return {
        "tensors": len(seen),
        "rank": rank,
        "alpha": actual,
        "scale": actual / rank,
        "bytes": target.stat().st_size,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Local Qwen2.5-Coder-3B-Instruct Q4_K_M GGUF")
    parser.add_argument("--model-root", type=Path, default=ROOT / "models")
    parser.add_argument("--out", type=Path, default=ROOT / ".devmind/gguf")
    args = parser.parse_args()
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf8"))["adapters"]
    base = gguf.GGUFReader(args.base)
    if (
        base.get_field("general.architecture").contents() != "qwen2"
        or base.get_field("qwen2.block_count").contents() != 36
    ):
        parser.error("Expected Qwen2.5-Coder-3B-Instruct")
    shapes = {t.name: tuple(map(int, t.shape)) for t in base.tensors}
    names = gguf.get_tensor_name_map(gguf.MODEL_ARCH.QWEN2, 36)
    args.out.mkdir(parents=True, exist_ok=True)
    check_space(
        args.out,
        sum((args.model_root / s["path"] / WEIGHTS).stat().st_size for s in manifest.values()),
    )
    with TemporaryDirectory(dir=args.out) as tmp:
        for name, spec in manifest.items():
            target = Path(tmp) / (name + ".gguf")
            stats = convert(args.model_root / spec["path"], spec, target, shapes, names)
            target.replace(args.out / target.name)
            print(name, json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
