"""Standalone demo for the DevOps agent."""

import asyncio
import json
from pathlib import Path

from backend.agents.devops.graph import build_graph

_FIXTURE_ROOT = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample-project"


async def main() -> None:
    """Run the DevOps graph on the local sample project."""
    files = [
        {"path": path.name, "content": path.read_text(encoding="utf-8")}
        for path in sorted(_FIXTURE_ROOT.glob("*.py"))
    ]
    result = await build_graph().ainvoke(
        {"run_id": "devops-demo", "files": files, "errors": []}
    )
    print("=" * 60)
    print("DEVOPS")
    print("=" * 60)
    print(json.dumps(result["devops_report"], indent=2))


if __name__ == "__main__":
    asyncio.run(main())
