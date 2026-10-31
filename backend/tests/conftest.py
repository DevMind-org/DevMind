"""Shared API test fixtures."""

from collections.abc import AsyncIterator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.config import Settings, get_settings
from backend.app.db import get_db
from backend.app.main import app
from backend.app.models import Base


@pytest_asyncio.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Provide an API client backed by an isolated in-memory database."""
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: Settings(
        jwt_secret="test-secret-that-is-long-enough-for-the-tests",
        jwt_expire_minutes=15,
        frontend_origin="http://localhost:5173",
        ollama_base_url="http://ollama.test",
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client

    app.dependency_overrides.clear()
    await test_engine.dispose()
