import asyncio
from pathlib import Path

from backend.agents.code_analysis.agent import analyze_file

project_root = Path(__file__).resolve().parents[3]
fixture_path = (
    project_root / "evaluation" / "benchmarks" / "fixtures" / "test_project" / "calculator.py"
)


async def main() -> None:
    result = await analyze_file(str(fixture_path))
    print("=" * 60)
    print("CODE ANALYSIS")
    print("=" * 60)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
