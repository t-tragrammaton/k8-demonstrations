import pytest


@pytest.mark.asyncio
async def test_health_ready_and_metrics(api_client) -> None:
    health = await api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = await api_client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["postgres"] == "ok"
    assert ready.json()["checks"]["redis"] == "ok"

    metrics = await api_client.get("/metrics")
    assert metrics.status_code == 200
    assert "docproc_api_requests_total" in metrics.text


@pytest.mark.asyncio
async def test_submit_and_fetch_job(api_client) -> None:
    created = await api_client.post(
        "/v1/jobs",
        json={"document_name": "notes.txt", "content": "hello platform"},
        headers={"X-Request-ID": "req-123"},
    )
    assert created.status_code == 202
    body = created.json()
    assert body["status"] == "queued"
    assert body["request_id"] == "req-123"
    assert created.headers["X-Request-ID"] == "req-123"

    fetched = await api_client.get(f"/v1/jobs/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_invalid_request_rejected(api_client) -> None:
    response = await api_client.post("/v1/jobs", json={"document_name": "", "content": ""})
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


@pytest.mark.asyncio
async def test_missing_job_returns_404(api_client) -> None:
    response = await api_client.get("/v1/jobs/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_duplicate_idempotency_key_returns_same_job(api_client) -> None:
    headers = {"Idempotency-Key": "same-job"}
    first = await api_client.post(
        "/v1/jobs",
        json={"document_name": "notes.txt", "content": "hello"},
        headers=headers,
    )
    second = await api_client.post(
        "/v1/jobs",
        json={"document_name": "notes.txt", "content": "hello"},
        headers=headers,
    )
    assert first.status_code == 202
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


@pytest.mark.asyncio
async def test_openapi_available(api_client) -> None:
    response = await api_client.get("/openapi.json")
    assert response.status_code == 200
    assert "/v1/jobs" in response.json()["paths"]
