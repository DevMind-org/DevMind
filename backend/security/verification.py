"""Behavioral verification. Only the disposable container imports the repository."""

import ast
import json
from pathlib import Path
from backend.security.sandbox import run_in_sandbox

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/postage"
# Test discovery and coverage run in the same untrusted domain. Treat output as evidence,
# never as authorization for external deployment.
RUNNER = """
import json,sys,subprocess,pathlib,xml.etree.ElementTree as ET
from coverage import Coverage
targets=json.loads(sys.argv[1])
cov=Coverage(data_file='.dmcoverage', include=targets)
cov.start()
import pytest
status=pytest.main(['-q','--disable-warnings','--tb=short','--junitxml=.dm.xml','-p','no:cacheprovider'])
cov.stop()
summary={'passed':0,'failed':0,'skipped':0,'errors':0,'collection_errors':0}
model={'passed':0,'failed':0}
if pathlib.Path('.dm.xml').exists():
 for t in ET.parse('.dm.xml').iter('testcase'):
  key='passed'
  if t.find('skipped') is not None: key='skipped'
  elif t.find('failure') is not None: key='failed'
  elif t.find('error') is not None: key='collection_errors' if int(status)==2 else 'errors'
  summary[key]+=1
  if key in model and t.get('classname','').split('.')[0]=='test_dm_model': model[key]+=1
detail={}
for path in targets:
 try:
  _,lines,_,missing,_=cov.analysis2(path)
  detail[path]=[len(lines)-len(missing),len(lines)]
 except Exception:
  detail[path]=None
print('DM_RESULT='+json.dumps(dict(summary,detail=detail,model=model)))
sys.exit(int(status))
"""


def example():
    return {p.name: p.read_text(encoding="utf8") for p in EXAMPLE.glob("*.py")}


def contract_tests():
    """Generate independent cases from the maintained, non-model contract."""
    spec = json.loads((EXAMPLE / "contract.json").read_text())
    parts = ["from rates import postage", "from service import checkout, application"]
    for kind, rows in spec.items():
        for n, row in enumerate(rows):
            parts.append(f"\ndef test_{kind}_{n}():")
            if kind == "api":
                x, status, body = row
                parts.extend(
                    [
                        "    statuses = []",
                        f"    result = application({{'QUERY_STRING': 'total={x}'}}, lambda s,h: statuses.append(s))",
                        f"    assert statuses[0].startswith('{status} ')",
                        f"    assert b''.join(result) == {body.encode()!r}",
                    ]
                )
            else:
                fn = "checkout" if kind == "integration" else "postage"
                parts.append(f"    assert {fn}({row[0]}) == {row[1]}")
    return "\n".join(parts) + "\n"


def proposed_fix(files):
    """Exact fixture repair, never applied to arbitrary repositories or the host."""
    if files.get("rates.py") != example()["rates.py"]:
        return None
    return {
        "file": "rates.py",
        "before": "total > 50",
        "after": "total >= 50",
        "reason": "The free shipping threshold includes 50.",
    }


def validated_test(text):
    tree = ast.parse(text)
    if not any(
        isinstance(n, ast.FunctionDef)
        and n.name.startswith("test_")
        and any(isinstance(s, ast.Assert) for s in ast.walk(n))
        for n in tree.body
    ):
        raise ValueError("No test with an assertion")
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names = [item.name for item in n.names]
        elif isinstance(n, ast.ImportFrom):
            names = [n.module]
        else:
            names = []
        if any(
            x in {"os", "subprocess", "socket", "sys", "ctypes", "shutil", "pathlib"} for x in names
        ):
            raise ValueError("Disallowed import")
        if isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            raise ValueError("Disallowed attribute")
        if isinstance(n, ast.Name) and n.id in {
            "exec",
            "eval",
            "open",
            "compile",
            "__import__",
            "breakpoint",
        }:
            raise ValueError("Disallowed builtin")
    return text


def prepare_pytest(text):
    """Resolve the common missing pytest import only after checking the original module."""
    validated_test(text)
    tree = ast.parse(text)
    uses = any(
        isinstance(n, ast.Name) and n.id == "pytest" and isinstance(n.ctx, ast.Load)
        for n in ast.walk(tree)
    )
    bound = any(
        (isinstance(n, ast.alias) and (n.asname or n.name) == "pytest")
        or (isinstance(n, ast.Name) and n.id == "pytest" and isinstance(n.ctx, ast.Store))
        or (isinstance(n, ast.arg) and n.arg == "pytest")
        for n in ast.walk(tree)
    )
    if not uses or bound:
        return text
    index = 0
    for i, statement in enumerate(tree.body):
        if (
            i == 0
            and isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Constant)
            and isinstance(statement.value.value, str)
        ) or (isinstance(statement, ast.ImportFrom) and statement.module == "__future__"):
            index = statement.end_lineno
        else:
            break
    lines = text.splitlines(keepends=True)
    lines.insert(index, "import pytest\n")
    fixed = "".join(lines)
    compile(fixed, "<pytest module>", "exec")
    return validated_test(fixed)


def verify(files):
    targets = [
        p
        for p in files
        if p.endswith(".py")
        and not Path(p).name.startswith("test")
        and not p.endswith("_test.py")
        and "tests" not in Path(p).parts
    ]
    result = run_in_sandbox(
        files,
        [
            "python",
            "-I",
            "-c",
            "import sys; sys.path.append('/work')\n" + RUNNER,
            json.dumps(targets),
        ],
        timeout=35,
    )
    summary = {
        "elapsed_ms": result["elapsed_ms"],
        "exit_code": result["exit_code"],
        "timeout": result["timed_out"],
        "coverage": None,
        "log": (result["stdout"] + "\n" + result["stderr"])[-1600:],
    }
    for line in result["stdout"].splitlines()[::-1]:
        if line.startswith("DM_RESULT="):
            data = json.loads(line.removeprefix("DM_RESULT="))
            summary.update(
                {
                    key: int(data[key])
                    for key in ("passed", "failed", "errors", "collection_errors", "skipped")
                }
            )
            if "test_dm_model.py" in files:
                summary["model_cases"] = {k: int(data["model"][k]) for k in ("passed", "failed")}
            summary["lines"] = detail = data["detail"]
            if set(detail) == set(targets) and all(detail.values()):
                covered = sum(p[0] for p in detail.values())
                total = sum(p[1] for p in detail.values())
                summary["coverage"] = round(100 * covered / total, 2) if total else None
            break
    summary["status"] = (
        "timeout"
        if result["timed_out"]
        else "pass"
        if result["exit_code"] == 0 and summary.get("passed")
        else "unavailable"
        if result["exit_code"] in (0, 5) or "passed" not in summary
        else "fail"
    )
    return summary
