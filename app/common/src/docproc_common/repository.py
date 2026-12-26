import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from docproc_common.models import Job, JobStatus
from docproc_common.processing import sha256_text
from docproc_common.schemas import JobCreateRequest


def utcnow() -> datetime:
    return datetime.now(UTC)


class DuplicateIdempotencyKey(Exception):
    def __init__(self, job: Job) -> None:
        super().__init__("idempotency key already exists")
        self.job = job


async def get_job(session: AsyncSession, job_id: uuid.UUID) -> Job | None:
    return await session.get(Job, job_id)


async def get_job_by_idempotency_key(session: AsyncSession, key: str) -> Job | None:
    result = await session.execute(select(Job).where(Job.idempotency_key == key))
    return result.scalar_one_or_none()


async def list_jobs(session: AsyncSession, *, limit: int = 50, offset: int = 0) -> tuple[list[Job], int]:
    total = await session.scalar(select(func.count()).select_from(Job))
    result = await session.execute(select(Job).order_by(Job.created_at.desc()).limit(limit).offset(offset))
    return list(result.scalars().all()), int(total or 0)


async def create_job(
    session: AsyncSession,
    payload: JobCreateRequest,
    *,
    request_id: str,
    idempotency_key: str | None,
    default_max_attempts: int,
    max_document_bytes: int,
) -> Job:
    encoded = payload.content.encode("utf-8")
    if len(encoded) > max_document_bytes:
        raise ValueError(f"document exceeds {max_document_bytes} bytes")

    if idempotency_key:
        existing = await get_job_by_idempotency_key(session, idempotency_key)
        if existing is not None:
            raise DuplicateIdempotencyKey(existing)

    job = Job(
        id=uuid.uuid4(),
        idempotency_key=idempotency_key,
        status=JobStatus.QUEUED,
        document_name=payload.document_name,
        content_type=payload.content_type,
        content=payload.content,
        content_sha256=sha256_text(payload.content),
        attempts=0,
        max_attempts=payload.max_attempts or default_max_attempts,
        request_id=request_id,
    )
    session.add(job)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if idempotency_key:
            existing = await get_job_by_idempotency_key(session, idempotency_key)
            if existing is not None:
                raise DuplicateIdempotencyKey(existing) from exc
        raise
    return job


async def claim_job(
    session: AsyncSession,
    job_id: uuid.UUID,
    *,
    lock_ttl_seconds: int,
) -> Job | None:
    now = utcnow()
    result = await session.execute(select(Job).where(Job.id == job_id).with_for_update())
    job = result.scalar_one_or_none()
    if job is None:
        return None
    if job.status in {JobStatus.COMPLETED, JobStatus.DEAD_LETTERED}:
        return job
    if job.status == JobStatus.PROCESSING and job.locked_until is not None and job.locked_until > now:
        return None

    job.status = JobStatus.PROCESSING
    job.attempts += 1
    job.started_at = now
    job.locked_until = now + timedelta(seconds=lock_ttl_seconds)
    job.updated_at = now
    job.error_message = None
    await session.flush()
    return job


async def complete_job(
    session: AsyncSession,
    job: Job,
    *,
    result: dict,
    duration_ms: int,
) -> Job:
    now = utcnow()
    job.status = JobStatus.COMPLETED
    job.result = result
    job.processing_duration_ms = duration_ms
    job.completed_at = now
    job.updated_at = now
    job.locked_until = None
    job.error_message = None
    await session.flush()
    return job


async def fail_job(
    session: AsyncSession,
    job: Job,
    *,
    error_message: str,
    duration_ms: int,
    retry: bool,
) -> Job:
    now = utcnow()
    job.processing_duration_ms = duration_ms
    job.error_message = error_message[:2000]
    job.updated_at = now
    job.locked_until = None
    if retry and job.attempts < job.max_attempts:
        job.status = JobStatus.QUEUED
        job.completed_at = None
    elif retry:
        job.status = JobStatus.DEAD_LETTERED
        job.completed_at = now
    else:
        job.status = JobStatus.FAILED
        job.completed_at = now
    await session.flush()
    return job


async def mark_enqueue_failed(session: AsyncSession, job: Job, error_message: str) -> Job:
    job.status = JobStatus.FAILED
    job.error_message = error_message
    job.updated_at = utcnow()
    await session.flush()
    return job


async def stale_processing_jobs(session: AsyncSession, *, older_than: datetime) -> list[Job]:
    stmt: Select[tuple[Job]] = select(Job).where(
        Job.status == JobStatus.PROCESSING,
        Job.locked_until.is_not(None),
        Job.locked_until < older_than,
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def requeue_job(session: AsyncSession, job: Job) -> Job:
    job.status = JobStatus.QUEUED
    job.locked_until = None
    job.updated_at = utcnow()
    await session.flush()
    return job


async def queued_jobs_missing_from_queue(session: AsyncSession) -> list[Job]:
    result = await session.execute(select(Job).where(Job.status == JobStatus.QUEUED))
    return list(result.scalars().all())
