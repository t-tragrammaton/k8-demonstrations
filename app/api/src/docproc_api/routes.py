import logging
import uuid

from docproc_common.db import check_database, session_scope
from docproc_common.metrics import JOBS_SUBMITTED, metrics_payload
from docproc_common.queue import QueueError
from docproc_common.repository import (
    DuplicateIdempotencyKey,
    create_job,
    get_job,
    list_jobs,
    mark_enqueue_failed,
)
from docproc_common.schemas import (
    HealthResponse,
    JobCreateRequest,
    JobListResponse,
    JobResponse,
    ReadyResponse,
)
from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from sqlalchemy.exc import SQLAlchemyError

DB_ERRORS = (SQLAlchemyError, OSError, ConnectionError)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["operations"])
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadyResponse, tags=["operations"])
async def ready(request: Request) -> ReadyResponse:
    checks: dict[str, str] = {}
    try:
        await check_database(request.app.state.engine)
        checks["postgres"] = "ok"
    except Exception:
        logger.exception("readiness database check failed", extra={"request_id": "-", "job_id": "-"})
        checks["postgres"] = "error"
    try:
        await request.app.state.queue.ping()
        checks["redis"] = "ok"
    except Exception:
        logger.exception("readiness redis check failed", extra={"request_id": "-", "job_id": "-"})
        checks["redis"] = "error"

    if any(value != "ok" for value in checks.values()) or not request.app.state.ready:
        raise HTTPException(status_code=503, detail="service is not ready")
    return ReadyResponse(status="ready", checks=checks)


@router.get("/metrics", tags=["operations"])
async def metrics(request: Request) -> Response:
    try:
        await request.app.state.queue.refresh_depth()
    except Exception:
        logger.warning("metrics queue depth refresh failed", extra={"request_id": "-", "job_id": "-"})
    payload, content_type = metrics_payload()
    return Response(content=payload, media_type=content_type)


@router.post("/v1/jobs", response_model=JobResponse, status_code=202, tags=["jobs"])
async def submit_job(
    payload: JobCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> JobResponse:
    settings = request.app.state.settings
    request_id = request.state.request_id
    if idempotency_key is not None:
        idempotency_key = idempotency_key.strip()
        if not idempotency_key or len(idempotency_key) > 128:
            raise HTTPException(status_code=400, detail="Idempotency-Key must be 1-128 characters")

    try:
        async with session_scope(request.app.state.session_factory) as session:
            try:
                job = await create_job(
                    session,
                    payload,
                    request_id=request_id,
                    idempotency_key=idempotency_key,
                    default_max_attempts=settings.job_max_attempts,
                    max_document_bytes=settings.max_document_bytes,
                )
            except DuplicateIdempotencyKey as exc:
                response.status_code = 200
                return JobResponse.model_validate(exc.job)
            except ValueError as exc:
                raise HTTPException(status_code=413, detail=str(exc)) from exc

            job_id = job.id
            snapshot = JobResponse.model_validate(job)
    except DB_ERRORS as exc:
        logger.exception("database error while creating job", extra={"request_id": request_id, "job_id": "-"})
        raise HTTPException(status_code=503, detail="database unavailable") from exc

    try:
        await request.app.state.queue.enqueue(job_id)
    except QueueError as exc:
        logger.exception("redis error while enqueueing job", extra={"request_id": request_id, "job_id": str(job_id)})
        try:
            async with session_scope(request.app.state.session_factory) as session:
                stored = await get_job(session, job_id)
                if stored is not None:
                    await mark_enqueue_failed(session, stored, "failed to enqueue job")
        except DB_ERRORS:
            logger.exception(
                "failed to mark job after enqueue failure",
                extra={"request_id": request_id, "job_id": str(job_id)},
            )
        raise HTTPException(status_code=503, detail="queue unavailable") from exc

    JOBS_SUBMITTED.inc()
    return snapshot


@router.get("/v1/jobs/{job_id}", response_model=JobResponse, tags=["jobs"])
async def read_job(job_id: uuid.UUID, request: Request) -> JobResponse:
    try:
        async with session_scope(request.app.state.session_factory) as session:
            job = await get_job(session, job_id)
            if job is None:
                raise HTTPException(status_code=404, detail="job not found")
            return JobResponse.model_validate(job)
    except HTTPException:
        raise
    except DB_ERRORS as exc:
        logger.exception(
            "database error while reading job",
            extra={"request_id": request.state.request_id, "job_id": str(job_id)},
        )
        raise HTTPException(status_code=503, detail="database unavailable") from exc


@router.get("/v1/jobs", response_model=JobListResponse, tags=["jobs"])
async def read_jobs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> JobListResponse:
    try:
        async with session_scope(request.app.state.session_factory) as session:
            jobs, total = await list_jobs(session, limit=limit, offset=offset)
            return JobListResponse(
                items=[JobResponse.model_validate(job) for job in jobs],
                total=total,
            )
    except DB_ERRORS as exc:
        logger.exception(
            "database error while listing jobs",
            extra={"request_id": request.state.request_id, "job_id": "-"},
        )
        raise HTTPException(status_code=503, detail="database unavailable") from exc
