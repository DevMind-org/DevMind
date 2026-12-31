"""Verify the arithmetic in historical HumanEval summaries without running their code."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess


def wilson(k, n):
    z = 1.96
    mid = (k + z**2 / 2) / (n + z**2)
    radius = z * math.sqrt(k * (1 - k / n) + z**2 / 4) / (n + z**2)
    return [round(mid - radius, 3), round(mid + radius, 3)]


def audit(data):
    n = data["n_problems"]
    if type(n) is not int or n < 1:
        raise ValueError("Invalid task count")
    for prefix in ("humaneval", "humanevalplus"):
        k = data[prefix + "_pass"]
        if type(k) is not int or not 0 <= k <= n:
            raise ValueError("Invalid pass count")
        if round(k / n, 3) != data[prefix + "_pass_at_1"] or wilson(k, n) != data[prefix + "_ci95"]:
            raise ValueError("Summary disagrees with reported counts")
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("revision")
    args = parser.parse_args()

    def git(*parts):
        return subprocess.check_output(["git", "-C", str(args.repository), *parts])

    sha = (
        git("rev-parse", "--verify", "--end-of-options", args.revision + "^{commit}")
        .decode()
        .strip()
    )
    paths = (
        git("ls-tree", "-r", "--name-only", sha, "evaluation/results/summary/")
        .decode()
        .splitlines()
    )
    rows = []
    for name in paths:
        if not name.endswith(".json"):
            continue
        raw = git("show", sha + ":" + name)
        data = json.loads(raw)
        n = audit(data)
        rows.append((data, n, hashlib.sha256(raw).hexdigest()))
    if not rows:
        raise ValueError("No summary JSON files found")
    print("# Historical code-generation results\n")
    print(
        f"Local supplement for revision `{sha}`. These are team-reported HumanEval and HumanEval+ results. The counts, proportions and Wilson intervals were checked for internal consistency. Original inference and grading were not repeated.\n"
    )
    print(
        "|Model|Precision|Hardware|HumanEval|HumanEval+|95% Wilson interval for HumanEval+|Truncated|Median ms/token|Peak GPU MB|"
    )
    print("|---|---|---|---:|---:|---|---:|---:|---:|")
    for d, n, _ in rows:
        print(
            f"|{d['model']}|{d['precision']}|{d['runtime']['device']}|{d['humaneval_pass']}/{n}|{d['humanevalplus_pass']}/{n}|{d['humanevalplus_ci95']}|{d['truncated']}|{d['median_ms_per_token']}|{d['peak_gpu_mb']}|"
        )
    print(
        "\nThese results use different tasks, hardware and scoring from the local study. Do not pool them. A paired comparison requires the underlying per-task observations.\n"
    )
    print("## Source SHA-256 digests\n")
    for d, _, digest in rows:
        print(f"* {d['run']} `{digest}`")


if __name__ == "__main__":
    main()
