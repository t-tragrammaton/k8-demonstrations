from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    database_url: str = "postgresql+asyncpg://docproc:docproc@127.0.0.1:5432/docproc"
    database_url_sync: str = "postgresql+psycopg://docproc:docproc@127.0.0.1:5432/docproc"
    redis_url: str = "redis://127.0.0.1:6379/0"

    job_queue_name: str = "docproc:jobs"
    job_processing_set: str = "docproc:processing"
    job_lock_ttl_seconds: int = Field(default=60, ge=5)
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    job_retry_backoff_seconds: float = Field(default=2.0, ge=0)
    worker_poll_timeout_seconds: int = Field(default=2, ge=1)
    worker_metrics_port: int = Field(default=9101, ge=0, le=65535)
    worker_recovery_interval_seconds: int = Field(default=10, ge=1)
    process_delay_ms: int = Field(default=50, ge=0)
    max_document_bytes: int = Field(default=65536, ge=1)
    shutdown_grace_seconds: int = Field(default=20, ge=1)
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=5, ge=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
