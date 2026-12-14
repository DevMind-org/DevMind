"""Shared API test fixtures."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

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


class MemoryPubSub:
    """In-memory pub/sub handle mirroring the redis.asyncio interface used."""

    def __init__(self, redis: "MemoryRedis", channel: str | None = None) -> None:
        self._redis = redis
        self._channel = channel
        self._queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    async def subscribe(self, channel: str) -> None:
        self._channel = channel
        self._redis._subscribers.setdefault(channel, set()).add(self._queue)
        if not self._redis._ignore_subscribe_messages:
            await self._queue.put(
                {"type": "subscribe", "channel": channel, "data": 1}
            )

    async def unsubscribe(self, channel: str | None = None) -> None:
        target = channel or self._channel
        if target:
            queues = self._redis._subscribers.get(target)
            if queues is not None:
                queues.discard(self._queue)

    async def aclose(self) -> None:
        await self.unsubscribe()

    async def listen(self) -> AsyncIterator[dict[str, Any]]:
        while True:
            yield await self._queue.get()


class MemoryRedis:
    """Small in-memory Redis double for API background-task tests."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.events: list[tuple[str, str]] = []
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = {}
        self._ignore_subscribe_messages = False

    async def set(self, key: str, value: str) -> None:
        self.values[key] = value

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)

    async def publish(self, channel: str, message: str) -> None:
        self.events.append((channel, message))
        for queue in list(self._subscribers.get(channel, set())):
            await queue.put(
                {"type": "message", "channel": channel, "data": message}
            )

    def pubsub(self, *, ignore_subscribe_messages: bool = False) -> MemoryPubSub:
        self._ignore_subscribe_messages = ignore_subscribe_messages
        return MemoryPubSub(self)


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
