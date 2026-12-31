"""Offline scoring. Never import a submitted program in this process."""

import argparse
import ast
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import statistics as stats

from evaluation.tasks import LABELS, CHECKS

ROOT = Path(os.getenv("DEVMIND_STUDY_OUT", "evaluation/results"))


def candidate(text):
    match = re.search(r"```(?:python|py)?\s*\n(.*?)```", text, re.S | re.I)
    return (match[1] if match else text).strip()


def grade(task, text):
    if task in LABELS:
        token = re.match(r"^\s*(yes|no)\b", text, re.I)
        yes = token[1].lower() == "yes" if token else None
        return dict(ok=yes == LABELS[task], predicted=yes)
    if task == "explain":
        low = text.lower()
        unique = bool(
            re.search(
                "unique|deduplicat|remov.{0,18}duplicat|eliminat.{0,18}duplicat|without duplicates",
                low,
            )
        )
        order = bool(re.search("order|first (appearance|occurrence)", low))
        return dict(ok=unique and order, unique=unique, order=order)
    from backend.security.sandbox import run_in_sandbox
    from backend.security.verification import verify, validated_test

    code = candidate(text)
    try:
        tree = ast.parse(code)
        compile(tree, "<candidate>", "exec")
    except (SyntaxError, ValueError, RecursionError):
        return dict(ok=False, compiled=False, executed=False)
    detail = dict(
        compiled=True,
        executed=False,
        ok=False,
        lines=len(code.splitlines()),
        branches=sum(
            isinstance(n, (ast.If, ast.For, ast.While, ast.IfExp, ast.BoolOp))
            for n in ast.walk(tree)
        ),
    )
    if task in CHECKS:
        result = run_in_sandbox(
            {"candidate.py": code, "check.py": "from candidate import *\n" + CHECKS[task]},
            ["python", "-I", "-c", "import sys; sys.path.append('/work'); import check"],
            10,
        )
        detail.update(
            executed=result["passed"],
            exit_code=result["exit_code"],
            timeout=result["timed_out"],
            ok=result["passed"]
            and (task != "refactor" or any(isinstance(n, ast.ListComp) for n in ast.walk(tree))),
        )
        return detail
    try:
        validated_test(code)
    except ValueError:
        return detail
    name, body, mutant = (
        ("fee.py", "def fee(n):\n    return 2 if n<5 else 0", "def fee(n): return 2")
        if task == "tests2"
        else (
            "clamp.py",
            "def lower(x):\n    if x>=0:\n        return x\n    return 0",
            "def lower(x): return x",
        )
    )
    result = verify({name: body, "test_generated.py": code})
    detail.update({key: value for key, value in result.items() if key != "log"})
    detail["executed"] = result["status"] == "pass"
    if detail["executed"]:
        altered = verify({name: mutant, "test_generated.py": code})
        detail["mutant_failures"] = altered.get("failed")
        detail["ok"] = bool(altered.get("failed"))
    return detail


def mean(items):
    vals = [item for item in items if item is not None]
    return round(stats.mean(vals), 3) if vals else None


def rate(items):
    v = mean(items)
    return round(100 * v, 1) if v is not None else None


def summarize(rows):
    t = [r for r in rows if r["task"] in LABELS]
    good = [r for r in t if LABELS[r["task"]]]
    tp = sum(r["score"]["predicted"] is True for r in good)
    fp = sum(r["score"]["predicted"] is True for r in t if r not in good)
    code = [r for r in rows if r["task"] in CHECKS]
    per_task = collections.defaultdict(list)
    for r in code:
        per_task[r["task"]].append(r["score"]["ok"])
    tests = [r["score"] for r in rows if r["task"].startswith("tests")]
    total = sum(r.get("passed", 0) + r.get("failed", 0) for r in tests)
    latency = [r["seconds"] for r in rows]
    usage = sum(r["tokens_out"] for r in rows)
    return dict(
        n=len(rows),
        score=rate(r["score"]["ok"] for r in rows),
        code=rate(r["score"]["ok"] for r in code),
        pass2=rate(any(v) for v in per_task.values() if len(v) == 2),
        compiled=rate(r["score"]["compiled"] for r in rows if "compiled" in r["score"]),
        execution=rate(r["score"]["executed"] for r in rows if "executed" in r["score"]),
        branches=mean(r["score"].get("branches") for r in code),
        mutant=rate(r["ok"] for r in tests),
        coverage=mean(r.get("coverage") for r in tests),
        unit_pass=round(100 * sum(r.get("passed", 0) for r in tests) / total, 2) if total else None,
        tp=tp,
        fp=fp,
        fn=len(good) - tp,
        precision=round(tp / (tp + fp), 3) if tp + fp else None,
        recall=round(tp / len(good), 3) if good else None,
        f1=round(2 * tp / (len(good) + tp + fp), 3) if good else None,
        sql=rate(r["score"]["ok"] for r in t if r["task"] == "sql"),
        seconds=mean(latency),
        sd=round(stats.stdev(latency), 3) if len(latency) > 1 else None,
        ttft=mean(r["ttft"] for r in rows),
        tps=round(usage / sum(latency), 2),
        gpu=round(max(r["gpu_mib"] for r in rows)),
        rss=round(max(r["rss_mib"] + r.get("ollama_rss_mib", 0) for r in rows)),
        tokens_in=mean(r["tokens_in"] for r in rows),
        tokens_out=mean(r["tokens_out"] for r in rows),
        joules=mean(r["joules"] for r in rows),
        cost_usd=round(stats.mean(latency) / 3600, 7),
    )


def main(replay):
    cache = ROOT / "grades.json"
    grades = json.loads(cache.read_text()) if cache.exists() else {}
    groups = collections.defaultdict(list)
    for path in sorted(ROOT.glob("*.jsonl")):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            calls = row.get("trajectory", [row])
            if "trajectory" in row:
                for key in ("seconds", "tokens_in", "tokens_out", "joules"):
                    row[key] = (
                        sum(c[key] for c in calls)
                        if all(c[key] is not None for c in calls)
                        else None
                    )
                for key in ("gpu_mib", "rss_mib"):
                    row[key] = max(c[key] for c in calls)
                row["ttft"] = calls[0]["ttft"]
            for i, output in enumerate(row["responses"]):
                key = hashlib.sha256((row["task"] + "\n" + output).encode()).hexdigest()
                if key not in grades:
                    if replay:
                        raise ValueError("Missing score for " + key)
                    grades[key] = grade(row["task"], output)
                    cache.write_text(json.dumps(grades, sort_keys=True, indent=2) + "\n")
                    print(path.stem, row["task"], len(grades), flush=True)
                if not i:
                    row["score"] = grades[key]
                elif row["variant"] == "batch":
                    row["second_score"] = grades[key]
            group = path.stem + "-" + row["variant"]
            groups[group].append(row)
    if "16-compact" in groups:
        groups["16-matched"] = [
            r for r in groups["16-compact"] if r["task"] in CHECKS or r["task"] == "tests"
        ]
    if "4-compact" in groups:
        groups["4-labels"] = [r for r in groups["4-compact"] if r["task"] in LABELS]
    summary = {label: summarize(rows) for label, rows in groups.items()}
    if "16-batch" in groups:
        summary["16-batch"]["batch_quality"] = rate(
            r[k]["ok"] for r in groups["16-batch"] for k in ("score", "second_score")
        )
    (ROOT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    import yaml

    public = Path("frontend/public") if ROOT == Path("evaluation/results") else ROOT / "public"
    public.mkdir(exist_ok=True)
    (public / "study.json").write_bytes((ROOT / "summary.json").read_bytes())
    registry = yaml.safe_load(Path("handoff/models.yaml").read_text(encoding="utf8"))["adapters"]
    (public / "registry.json").write_text(
        json.dumps(
            {key: {k: v[k] for k in ("sha256", "r", "lora_alpha")} for key, v in registry.items()},
            indent=2,
        )
        + "\n"
    )
    table = []
    for fields in (
        [
            "n",
            "score",
            "code",
            "pass2",
            "compiled",
            "execution",
            "mutant",
            "coverage",
            "unit_pass",
            "branches",
        ],
        ["tp", "fp", "fn", "precision", "recall", "f1", "sql"],
        [
            "seconds",
            "sd",
            "ttft",
            "tps",
            "gpu",
            "rss",
            "tokens_in",
            "tokens_out",
            "joules",
            "cost_usd",
        ],
    ):
        table.extend(["|Run|" + "|".join(fields) + "|", "|---|" + "---:|" * len(fields)])
        for label, values in summary.items():
            table.append(
                "|"
                + label
                + "|"
                + "|".join(str(values[f]) if values[f] is not None else "—" for f in fields)
                + "|"
            )
        table.append("")
    (ROOT / "tables.md").write_text("\n".join(table), encoding="utf8")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="820" height="'
        + str(95 + len(groups) * 35)
        + '"><rect width="100%" height="100%" fill="#f5f8fb"/><g font-family="sans-serif" fill="#18334f" font-size="15"><text x="20" y="32" font-weight="bold">Condition</text><text x="205" y="32">Task checks passed (%)</text><text x="515" y="32">Mean wall time (s)</text>'
    ]
    limit = max(v["seconds"] for v in summary.values())
    for n, (label, item) in enumerate(summary.items()):
        y = 57 + n * 35
        svg.append(f'<text x="20" y="{y + 14}">{label}</text>')
        for x, key, scale, color in [
            (205, "score", 2.15, "#147f81"),
            (515, "seconds", 215 / limit, "#3866bd"),
        ]:
            width = item[key] * scale
            svg.append(
                f'<rect x="{x}" y="{y}" width="{width}" height="18" rx="3" fill="{color}"/><text x="{x + width + 7}" y="{y + 14}">{item[key]}</text>'
            )
    (ROOT / "study.svg").write_text("".join(svg) + "</g></svg>")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    main(parser.parse_args().replay)
