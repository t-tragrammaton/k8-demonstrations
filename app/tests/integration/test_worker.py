import asyncio
import uuid

import pytest
from docproc_common.models import JobStatus
from docproc_common.repository import get_job
from docproc_worker.main import Worker
from sqlalchemy import text


async def _wait_for_status(session_factory, job_id, expected: set[str], timeout: float = 8.0):
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        async with session_factory() as session:
            job = await get_job(session, job_id)
            if job is not None and job.status.value in expected:
                return job
        await asyncio.sleep(0.1)
    raise AssertionError(f"job {job_id} did not reach {expected}")


@pytest.mark.asyncio
async def test_worker_processes_submitted_job(api_client, session_factory, clean_state) -> None:
    created = await api_client.post(
        "/v1/jobs",
        json={"document_name": "notes.txt", "content": "alpha beta gamma"},
    )
    job_id = uuid.UUID(created.json()["id"])

    worker = Worker()
    task = asyncio.create_task(worker.start())
    try:
        job = await _wait_for_status(session_factory, job_id, {"completed"})
        assert job.result["word_count"] == 3
        assert job.processing_duration_ms is not None
    finally:
        worker.request_stop()
        await asyncio.wait_for(task, timeout=5)


@pytest.mark.asyncio
async def test_retry_exhaustion_dead_letters_job(api_client, session_factory, clean_state) -> None:
    created = await api_client.post(
        "/v1/jobs",
        json={
            "document_name": "retry.txt",
            "content": "always __TRANSIENT_FAIL__",
            "max_attempts": 2,
        },
    )
    job_id = uuid.UUID(created.json()["id"])

    worker = Worker()
    task = asyncio.create_task(worker.start())
    try:
        job = await _wait_for_status(session_factory, job_id, {"dead_lettered"}, timeout=10)
        assert job.attempts == 2
        assert job.error_message is not None
    finally:
        worker.request_stop()
        await asyncio.wait_for(task, timeout=5)


@pytest.mark.asyncio
async def test_permanent_failure_does_not_retry(api_client, session_factory, clean_state) -> None:
    created = await api_client.post(
        "/v1/jobs",
        json={"document_name": "fail.txt", "content": "__PERMANENT_FAIL__"},
    )
    job_id = uuid.UUID(created.json()["id"])

    worker = Worker()
    task = asyncio.create_task(worker.start())
    try:
        job = await _wait_for_status(session_factory, job_id, {"failed"})
        assert job.attempts == 1
    finally:
        worker.request_stop()
        await asyncio.wait_for(task, timeout=5)


@pytest.mark.asyncio
async def test_malformed_message_does_not_crash_worker(session_factory, redis_client, clean_state) -> None:
    await redis_client.lpush("docproc:jobs", "this-is-not-json")
    worker = Worker()
    task = asyncio.create_task(worker.start())
    await asyncio.sleep(1.5)
    assert not task.done()
    worker.request_stop()
    await asyncio.wait_for(task, timeout=5)


@pytest.mark.asyncio
async def test_duplicate_processing_is_skipped(api_client, session_factory, redis_client, clean_state) -> None:
    created = await api_client.post(
        "/v1/jobs",
        json={"document_name": "notes.txt", "content": "once only"},
    )
    job_id = created.json()["id"]
    await redis_client.lpush("docproc:jobs", f'{{"job_id": "{job_id}"}}')

    worker = Worker()
    task = asyncio.create_task(worker.start())
    try:
        job = await _wait_for_status(session_factory, uuid.UUID(job_id), {"completed"})
        first_completed = job.completed_at
        await asyncio.sleep(0.5)
        async with session_factory() as session:
            again = await get_job(session, uuid.UUID(job_id))
            assert again is not None
            assert again.status == JobStatus.COMPLETED
            assert again.completed_at == first_completed
            assert again.attempts == 1
    finally:
        worker.request_stop()
        await asyncio.wait_for(task, timeout=5)


@pytest.mark.asyncio
async def test_stale_processing_job_is_recovered(session_factory, engine, redis_client, clean_state) -> None:
    job_id = uuid.uuid4()
    async with engine.begin() as connection:
        await connection.execute(
            text(
                """
                INSERT INTO jobs (
                    id, status, document_name, content_type, content, content_sha256,
                    attempts, max_attempts, locked_until
                ) VALUES (
                    :id, 'processing', 'stale.txt', 'text/plain', 'recover me',
                    'abc', 1, 3, NOW() - INTERVAL '5 seconds'
                )
                """
            ),
            {"id": job_id},
        )

    worker = Worker()
    recovered = await worker.recover_stale_jobs()
    assert recovered == 1
    async with session_factory() as session:
        job = await get_job(session, job_id)
        assert job is not None
        assert job.status == JobStatus.QUEUED
    depth = await redis_client.llen("docproc:jobs")
    assert depth >= 1
    await worker._shutdown()


@pytest.mark.asyncio
async def test_graceful_shutdown_stops_worker(clean_state) -> None:
    worker = Worker()
    task = asyncio.create_task(worker.start())
    await asyncio.sleep(0.3)
    worker.request_stop()
    await asyncio.wait_for(task, timeout=5)
    assert task.done()
    assert task.exception() is None
