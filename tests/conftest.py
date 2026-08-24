from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.core.database import get_async_db
from app.core.redis import close_redis_pool, get_redis_client
from app.main import app
from app.models.base import Base


@pytest_asyncio.fixture(scope="function")
async def db_session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    yield factory

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(db_session_factory) -> AsyncGenerator[AsyncSession, None]:
    async with db_session_factory() as session:
        yield session


@pytest_asyncio.fixture(scope="function")
async def client(db_session_factory) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with db_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_async_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function", autouse=True)
async def clean_redis():
    client = get_redis_client()
    try:
        await client.flushdb()
    except Exception:
        pass
    yield
    try:
        await client.flushdb()
        await close_redis_pool()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def mock_external_services(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.main.s3_client.ensure_bucket_exists", AsyncMock())
    monkeypatch.setattr("app.services.task.s3_client.upload_file", AsyncMock())
    monkeypatch.setattr("app.services.task.process_audio_task.delay", MagicMock())
