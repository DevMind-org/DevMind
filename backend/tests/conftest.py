"""Shared API test fixtures."""

from collections.abc import AsyncIterator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.config import Settings, get_settings
from backend.app.db import get_db
from backend.app.main import app
from backend.app.models import Base
from backend.app.redis_client import get_redis
from backend.security.approval import configure_approval_session_factory
from backend.security.audit import configure_audit_session_factory


class MemoryRedis:
    """Small in-memory Redis double for API background-task tests."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.events: list[tuple[str, str]] = []

    async def set(self, key: str, value: str) -> None:
        self.values[key] = value

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)

    async def publish(self, channel: str, message: str) -> None:
        self.events.append((channel, message))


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

    redis_client = MemoryRedis()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = lambda: redis_client
    app.dependency_overrides[get_settings] = lambda: Settings(
        jwt_secret="test-secret-that-is-long-enough-for-the-tests",
        jwt_expire_minutes=15,
        frontend_origin="http://localhost:5173",
        ollama_base_url="http://ollama.test",
    )
    app.state.redis = redis_client
    app.state.session_factory = session_factory
    configure_audit_session_factory(session_factory)
    configure_approval_session_factory(session_factory)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client

    configure_audit_session_factory(None)
    configure_approval_session_factory(None)
    app.dependency_overrides.clear()
    del app.state.redis
    del app.state.session_factory
    await test_engine.dispose()
