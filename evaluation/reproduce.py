"""Single entry point for the published study, regrading and new measurements."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

GROUPS = {
    "16": 66,
    "4": 18,
    "8": 18,
    "fp16": 18,
    "calibration": 8,
    "team": 8,
    "phi": 18,
    "llama": 18,
    "general": 18,
}


def validate(root):
    for name, count in GROUPS.items():
        records = [
            json.loads(line)
            for line in (root / (name + ".jsonl")).read_text(encoding="utf8").splitlines()
        ]
        keys = {(r["variant"], r["task"], r["seed"]) for r in records}
        if (
            len(records) != count
            or len(keys) != count
            or any(r["dataset"] != "devmind-heldout-v1" for r in records)
        ):
            raise ValueError(f"Incomplete or inconsistent run {name}")
    print(sum(GROUPS.values()), "unique condition/task/seed records", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("replay", "regrade", "fresh"))
    parser.add_argument("--name", default="replication")
    parser.add_argument("--resume", action="store_true", help="Continue a previous fresh run")
    args = parser.parse_args()
    published = Path("evaluation/results")
    root = published
    env = os.environ.copy()
    for key in ("DEVMIND_STUDY_OUT", "DEVMIND_STUDY_ADAPTER"):
        env.pop(key, None)

    def execute(module, *args):
        subprocess.run([sys.executable, "-m", "evaluation." + module, *args], env=env, check=True)

    if args.mode != "replay":
        if not args.name.isidentifier():
            parser.error("Choose a simple directory name")
        target = Path(".devmind") / args.name
        target.mkdir(parents=True, exist_ok=args.mode == "fresh" and args.resume)
        root = target / "results"
        root.mkdir(exist_ok=args.resume)
        env.update(DEVMIND_STUDY_OUT=str(root), DEVMIND_STUDY_ADAPTER=str(target / "calibration"))
        if args.mode == "fresh":
            for group in GROUPS:
                if group == "calibration" and not (root / "training.json").exists():
                    execute("study", "train")
                execute("study", group)
        else:
            for path in [*published.glob("*.jsonl"), published / "training.json"]:
                shutil.copyfile(path, root / path.name)
    validate(root)
    execute("score", *(["--replay"] if args.mode == "replay" else []))
    print("Study written to", root)
    if args.mode == "regrade":
        if json.loads((root / "summary.json").read_text()) != json.loads(
            (published / "summary.json").read_text()
        ):
            raise SystemExit("Independent grading disagrees with the published summary")
        print("All summary values reproduced from raw generations without the grade cache")


if __name__ == "__main__":
    main()
