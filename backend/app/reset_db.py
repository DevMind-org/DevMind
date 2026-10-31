"""Database reset command for development."""

import asyncio

from backend.app.db import engine, reset_tables


async def main() -> None:
    """Drop and recreate application tables."""
    try:
        await reset_tables()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
