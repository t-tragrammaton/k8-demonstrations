import asyncio
import logging
import os
import signal
import time
import uuid

from docproc_common.config import get_settings
from docproc_common.db import check_database, create_engine, create_session_factory, session_scope
from docproc_common.logging import configure_logging
from docproc_common.metrics import (
    JOB_DURATION,
    JOB_FAILURES,
    JOBS_PROCESSED,
    WORKER_IN_FLIGHT,
    WORKER_UP,
)
from docproc_common.models import JobStatus
from docproc_common.processing import (
    PermanentProcessingError,
    TransientProcessingError,
    process_document,
)
from docproc_common.queue import JobQueue, QueueError, create_redis
from docproc_common.repository import (
    claim_job,
    complete_job,
    fail_job,
    get_job,
    requeue_job,
    stale_processing_jobs,
    utcnow,
)
from prometheus_client import start_http_server
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


class Worker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.engine = create_engine(self.settings)
        self.session_factory = create_session_factory(self.engine)
        self.redis = create_redis(self.settings)
        self.queue = JobQueue(self.redis, self.settings)
        self.owner = f"worker-{os.getpid()}-{uuid.uuid4()}"
        self._stop = asyncio.Event()
        self._current_job: uuid.UUID | None = None

    def request_stop(self) -> None:
        logger.info("worker stop requested", extra={"request_id": "-", "job_id": "-"})
        self._stop.set()

    async def start(self) -> None:
        configure_logging(self.settings.log_level)
        if self.settings.worker_metrics_port:
            start_http_server(self.settings.worker_metrics_port)
        WORKER_UP.set(1)
        logger.info("worker starting", extra={"request_id": "-", "job_id": "-"})
        recovery_task = asyncio.create_task(self._recovery_loop())
        try:
            await self._consume_loop()
        finally:
            WORKER_UP.set(0)
            recovery_task.cancel()
            try:
                await recovery_task
            except asyncio.CancelledError:
                pass
            await self._shutdown()

    async def _consume_loop(self) -> None:
        while not self._stop.is_set():
            try:
                payload = await self.queue.dequeue(self.settings.worker_poll_timeout_seconds)
            except QueueError:
                logger.exception("redis dequeue failed", extra={"request_id": "-", "job_id": "-"})
                await asyncio.sleep(1)
                continue
            if payload is None:
                continue
            await self.handle_payload(payload)

    async def handle_payload(self, payload: str) -> None:
        try:
            job_id = self.queue.parse_message(payload)
        except ValueError:
            JOB_FAILURES.labels("malformed").inc()
            logger.warning(
                "dropping malformed queue message",
                extra={"request_id": "-", "job_id": "-", "payload": payload[:200]},
            )
            return
        await self.process_job(job_id)

    async def process_job(self, job_id: uuid.UUID) -> None:
        locked = False
        try:
            locked = await self.queue.acquire_lock(job_id, self.owner)
        except QueueError:
            logger.exception("lock acquisition failed", extra={"request_id": "-", "job_id": str(job_id)})
            await self._safe_requeue(job_id)
            return
        if not locked:
            logger.info("job already locked", extra={"request_id": "-", "job_id": str(job_id)})
            return

        self._current_job = job_id
        WORKER_IN_FLIGHT.inc()
        started = time.perf_counter()
        try:
            await self.queue.mark_processing(job_id)
            async with session_scope(self.session_factory) as session:
                job = await claim_job(session, job_id, lock_ttl_seconds=self.settings.job_lock_ttl_seconds)
                if job is None:
                    logger.info(
                        "job claim skipped",
                        extra={"request_id": "-", "job_id": str(job_id)},
                    )
                    return
                if job.status in {JobStatus.COMPLETED, JobStatus.DEAD_LETTERED}:
                    logger.info(
                        "job already terminal",
                        extra={"request_id": "-", "job_id": str(job_id)},
                    )
                    return
                document_name = job.document_name
                content = job.content
                content_type = job.content_type
                request_id = job.request_id or "-"

            try:
                result = await asyncio.to_thread(
                    process_document,
                    document_name=document_name,
                    content=content,
                    content_type=content_type,
                    delay_ms=self.settings.process_delay_ms,
                )
            except PermanentProcessingError as exc:
                await self._record_failure(job_id, str(exc), started, retry=False, kind="permanent")
                return
            except TransientProcessingError as exc:
                await self._record_failure(job_id, str(exc), started, retry=True, kind="transient")
                return
            except Exception as exc:
                logger.exception(
                    "unexpected processing error",
                    extra={"request_id": request_id, "job_id": str(job_id)},
                )
                await self._record_failure(job_id, str(exc), started, retry=True, kind="unexpected")
                return

            duration_ms = int((time.perf_counter() - started) * 1000)
            async with session_scope(self.session_factory) as session:
                job = await get_job(session, job_id)
                if job is None:
                    return
                if job.status == JobStatus.COMPLETED:
                    return
                await complete_job(session, job, result=result, duration_ms=duration_ms)
            JOB_DURATION.observe(duration_ms / 1000)
            JOBS_PROCESSED.labels("completed").inc()
            logger.info(
                "job completed",
                extra={"request_id": request_id, "job_id": str(job_id), "duration_ms": duration_ms},
            )
        except SQLAlchemyError:
            logger.exception("database error while processing job", extra={"request_id": "-", "job_id": str(job_id)})
            await self._safe_requeue(job_id)
        finally:
            try:
                await self.queue.clear_processing(job_id)
            except QueueError:
                logger.warning("failed to clear processing marker", extra={"request_id": "-", "job_id": str(job_id)})
            if locked:
                try:
                    await self.queue.release_lock(job_id, self.owner)
                except QueueError:
                    logger.warning("failed to release job lock", extra={"request_id": "-", "job_id": str(job_id)})
            WORKER_IN_FLIGHT.dec()
            self._current_job = None

    async def _record_failure(
        self,
        job_id: uuid.UUID,
        error_message: str,
        started: float,
        *,
        retry: bool,
        kind: str,
    ) -> None:
        duration_ms = int((time.perf_counter() - started) * 1000)
        JOB_FAILURES.labels(kind).inc()
        async with session_scope(self.session_factory) as session:
            job = await get_job(session, job_id)
            if job is None:
                return
            await fail_job(
                session,
                job,
                error_message=error_message,
                duration_ms=duration_ms,
                retry=retry,
            )
            status = job.status
            attempts = job.attempts
            max_attempts = job.max_attempts
        JOB_DURATION.observe(duration_ms / 1000)
        if status == JobStatus.QUEUED:
            if self.settings.job_retry_backoff_seconds:
                await asyncio.sleep(self.settings.job_retry_backoff_seconds)
            await self.queue.enqueue(job_id)
            JOBS_PROCESSED.labels("retried").inc()
            logger.warning(
                "job retry scheduled",
                extra={
                    "request_id": "-",
                    "job_id": str(job_id),
                    "attempts": attempts,
                    "max_attempts": max_attempts,
                },
            )
            return
        outcome = "dead_lettered" if status == JobStatus.DEAD_LETTERED else "failed"
        JOBS_PROCESSED.labels(outcome).inc()
        logger.error(
            "job reached terminal failure",
            extra={"request_id": "-", "job_id": str(job_id), "outcome": outcome},
        )

    async def _safe_requeue(self, job_id: uuid.UUID) -> None:
        try:
            await self.queue.enqueue(job_id)
        except QueueError:
            logger.exception("failed to requeue job", extra={"request_id": "-", "job_id": str(job_id)})

    async def recover_stale_jobs(self) -> int:
        recovered_ids: list = []
        async with session_scope(self.session_factory) as session:
            stale = await stale_processing_jobs(session, older_than=utcnow())
            for job in stale:
                await requeue_job(session, job)
                recovered_ids.append(job.id)
        for job_id in recovered_ids:
            try:
                await self.queue.clear_processing(job_id)
                await self.queue.enqueue(job_id)
            except QueueError:
                logger.exception(
                    "failed to requeue stale job",
                    extra={"request_id": "-", "job_id": str(job_id)},
                )
        recovered = len(recovered_ids)
        if recovered:
            logger.warning(
                "recovered stale jobs",
                extra={"request_id": "-", "job_id": "-", "count": recovered},
            )
        return recovered

    async def _recovery_loop(self) -> None:
        while not self._stop.is_set():
            try:
                await check_database(self.engine)
                await self.queue.ping()
                await self.recover_stale_jobs()
                await self.queue.refresh_depth()
            except Exception:
                logger.exception("worker recovery loop failed", extra={"request_id": "-", "job_id": "-"})
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.settings.worker_recovery_interval_seconds)
            except TimeoutError:
                continue

    async def _shutdown(self) -> None:
        logger.info("worker shutting down", extra={"request_id": "-", "job_id": "-"})
        await self.redis.aclose()
        await self.engine.dispose()


async def _run() -> None:
    worker = Worker()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, worker.request_stop)
    await worker.start()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
