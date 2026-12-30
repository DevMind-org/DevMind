"""Standalone demo for the debug agent."""

import asyncio
import json
from pathlib import Path

from backend.agents.debug.graph import build_graph

_FIXTURE_ROOT = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample-project"


async def main() -> None:
    """Propose fixes for a synthetic failing test on the sample project."""
    files = [
        {"path": path.name, "content": path.read_text(encoding="utf-8")}
        for path in sorted(_FIXTURE_ROOT.glob("*.py"))
    ]
    result = await build_graph().ainvoke(
        {
            "run_id": "debug-demo",
            "files": files,
            "errors": [],
            "test_results": {
                "test_generation": {
                    "passed": 0,
                    "failed": 1,
                    "failing_test_names": ["test_calculator.py::test_add"],
                    "stdout": "FAILED test_calculator.py::test_add - AssertionError",
                    "stderr": "",
                }
            },
        }
    )
    print("=" * 60)
    print("DEBUG")
    print("=" * 60)
    print(json.dumps(result["debug_report"], indent=2))


if __name__ == "__main__":
    asyncio.run(main())
