import asyncio
import json

from backend.agents.code_analysis.graph import build_graph


async def main() -> None:
    result = await build_graph().ainvoke({"errors": []})
    print("=" * 60)
    print("CODE ANALYSIS")
    print("=" * 60)
    print(json.dumps(result["final_report"], indent=2))


if __name__ == "__main__":
    asyncio.run(main())
