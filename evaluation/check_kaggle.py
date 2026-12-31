"""Check the public evaluation recipe and aggregate local records without running notebook code."""

import argparse
import hashlib
import json
from pathlib import Path
import re

REF = "laghrissimehdi/notebook0e0bde509a"
DIGEST = "703ff0c91891bd9003f207898b17a17ed68eef11ca164f2143a4589aa4629083"
JOBS = {
    "t2": ("ft", "ft_rep1.08"),
    "t3": ("base", "ft"),
    "t4": ("base", "ft"),
}


def score_cause(row):
    """Compare the JSON cause field with the supplied label. Count invalid JSON as wrong."""
    text = row["output"].strip()
    fenced = re.search(r"```[a-zA-Z0-9_]*[ \t]*\r?\n(.*?)```", text, re.S)
    text = fenced[1] if fenced else re.sub(r"^```\w*\s*|```$", "", text)
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return False
    return isinstance(obj, dict) and obj.get("cause") == row["gold"]["cause"]


def audit(payload, raw):
    metadata = payload["metadata"]
    source = payload["blob"]["source"]
    assert metadata["ref"] == REF and metadata["currentVersionNumber"] == 3
    assert not metadata["isPrivate"] and hashlib.sha256(source.encode()).hexdigest() == DIGEST
    code = "\n".join("".join(c["source"]) for c in json.loads(source)["cells"])
    assert '"do_sample": False' in code and "PeftModel.from_pretrained" in code
    assert "--batch-size 6" in code
    result = dict(
        notebook=f"https://www.kaggle.com/code/{REF}",
        version=3,
        source_sha256=DIGEST,
        hardware=metadata["machineShape"],
        max_batch_size=6,
        slices={},
    )
    for task, labels in JOBS.items():
        reference = None
        for label in labels:
            assert f"{task}:{label}" in code
            name = f"eval_{task}_{label}.json"
            content = (raw / name).read_bytes()
            data = json.loads(content)
            rows = data["rows"]
            assert data["batch_size"] == 6
            assert len(rows) == (40 if task == "t3" else 30)
            assert all(r["stage"] == task and r["label"] == label for r in rows)
            assert all(r["ttft_s"] is None for r in rows)
            keys = [(r["idx"], r["repo"], r["lang"], r["gold"]) for r in rows]
            if reference is None:
                reference = keys
            else:
                assert keys == reference
            check = dict(
                sha256=hashlib.sha256(content).hexdigest(),
                rows=len(rows),
                batch_sizes=sorted({r["batch_size"] for r in rows}),
                ttft_observations=0,
            )
            if task == "t3":
                scores = [score_cause(r) for r in rows]
                assert scores == [r["cause_ok"] for r in rows]
                check["rescored_cause_correct"] = sum(scores)
            result["slices"][name] = check
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path, help="Kaggle kernels/pull response for version 3")
    parser.add_argument(
        "raw", type=Path, help="Local directory containing the six kaggle-v3 JSON files"
    )
    args = parser.parse_args()
    result = audit(json.loads(args.payload.read_bytes()), args.raw)
    print(json.dumps(result, indent=2))
