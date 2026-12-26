import os
from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://docproc:docproc@127.0.0.1:5432/docproc")
os.environ.setdefault("DATABASE_URL_SYNC", "postgresql+psycopg://docproc:docproc@127.0.0.1:5432/docproc")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6379/0")
os.environ.setdefault("PROCESS_DELAY_MS", "0")
os.environ.setdefault("JOB_RETRY_BACKOFF_SECONDS", "0")
os.environ.setdefault("WORKER_POLL_TIMEOUT_SECONDS", "1")
os.environ.setdefault("WORKER_RECOVERY_INTERVAL_SECONDS", "1")
os.environ.setdefault("WORKER_METRICS_PORT", "0")

from docproc_common.config import get_settings
from docproc_common.db import create_engine, create_session_factory
from docproc_common.queue import create_redis


def pytest_configure() -> None:
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def settings():
    get_settings.cache_clear()
    return get_settings()


@pytest_asyncio.fixture
async def engine(settings):
    engine = create_engine(settings)
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(f"PostgreSQL is not available: {exc}")
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(engine):
    return create_session_factory(engine)


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncIterator[AsyncSession]:
    session = session_factory()
    try:
        yield session
    finally:
        await session.close()


@pytest_asyncio.fixture
async def redis_client(settings):
    client = create_redis(settings)
    try:
        await client.ping()
    except Exception as exc:
        await client.aclose()
        pytest.skip(f"Redis is not available: {exc}")
    yield client
    await client.aclose()


@pytest_asyncio.fixture
async def clean_state(engine, redis_client, settings):
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE TABLE jobs"))
    await redis_client.flushdb()
    yield
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE TABLE jobs"))
    await redis_client.flushdb()


@pytest_asyncio.fixture
async def api_client(clean_state) -> AsyncIterator[AsyncClient]:
    from docproc_api.main import create_app

    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


@pytest.fixture
def anyio_backend() -> Iterator[str]:
    yield "asyncio"
