import pytest
from docproc_api.main import create_app
from docproc_common.config import get_settings
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_ready_fails_when_database_url_is_invalid(monkeypatch, redis_client) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+asyncpg://docproc:docproc@127.0.0.1:1/docproc",
    )
    get_settings.cache_clear()
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            health = await client.get("/health")
            ready = await client.get("/ready")
            submit = await client.post(
                "/v1/jobs",
                json={"document_name": "notes.txt", "content": "hello"},
            )
    get_settings.cache_clear()
    assert health.status_code == 200
    assert ready.status_code == 503
    assert submit.status_code == 503


@pytest.mark.asyncio
async def test_ready_fails_when_redis_url_is_invalid(monkeypatch, engine) -> None:
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")
    get_settings.cache_clear()
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            health = await client.get("/health")
            ready = await client.get("/ready")
            submit = await client.post(
                "/v1/jobs",
                json={"document_name": "notes.txt", "content": "hello"},
            )
    get_settings.cache_clear()
    assert health.status_code == 200
    assert ready.status_code == 503
    assert submit.status_code == 503


@pytest.mark.asyncio
async def test_database_integration_round_trip(engine, clean_state) -> None:
    async with engine.begin() as connection:
        result = await connection.exec_driver_sql("SELECT COUNT(*) FROM jobs")
        assert result.scalar_one() == 0


@pytest.mark.asyncio
async def test_redis_integration_round_trip(redis_client, clean_state) -> None:
    await redis_client.lpush("docproc:jobs", '{"job_id": "00000000-0000-0000-0000-000000000099"}')
    value = await redis_client.brpop("docproc:jobs", timeout=1)
    assert value is not None
