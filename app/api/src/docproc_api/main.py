import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from docproc_common.config import get_settings
from docproc_common.db import create_engine, create_session_factory
from docproc_common.logging import configure_logging
from docproc_common.metrics import API_ERRORS, API_REQUEST_DURATION, API_REQUESTS
from docproc_common.queue import JobQueue, create_redis
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from docproc_api.routes import router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings)
    redis = create_redis(settings)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.redis = redis
    app.state.queue = JobQueue(redis, settings)
    app.state.ready = True
    logger.info("api starting", extra={"request_id": "-", "job_id": "-"})
    try:
        yield
    finally:
        app.state.ready = False
        logger.info("api shutting down", extra={"request_id": "-", "job_id": "-"})
        await redis.aclose()
        await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Document Processing API",
        description=(
            "Accepts document-processing jobs, persists them in PostgreSQL, "
            "and enqueues work for asynchronous workers."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(router)

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        try:
            response = await call_next(request)
        except Exception:
            duration = time.perf_counter() - started
            API_REQUESTS.labels(request.method, route_path, "500").inc()
            API_REQUEST_DURATION.labels(request.method, route_path).observe(duration)
            API_ERRORS.labels(route_path).inc()
            logger.exception(
                "unhandled request error",
                extra={"request_id": request_id, "job_id": "-"},
            )
            return JSONResponse(
                status_code=500,
                content={
                    "error": "internal_error",
                    "detail": "an unexpected error occurred",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            )

        duration = time.perf_counter() - started
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        status = str(response.status_code)
        API_REQUESTS.labels(request.method, route_path, status).inc()
        API_REQUEST_DURATION.labels(request.method, route_path).observe(duration)
        if response.status_code >= 500:
            API_ERRORS.labels(route_path).inc()
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request completed",
            extra={
                "request_id": request_id,
                "job_id": "-",
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round(duration * 1000, 2),
            },
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "-")
        return JSONResponse(
            status_code=422,
            content={
                "error": "validation_error",
                "detail": exc.errors(),
                "request_id": request_id,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "-")
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "http_error",
                "detail": detail,
                "request_id": request_id,
            },
        )

    return app


app = create_app()
