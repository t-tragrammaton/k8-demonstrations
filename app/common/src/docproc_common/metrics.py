from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

API_REQUESTS = Counter(
    "docproc_api_requests_total",
    "Total HTTP requests handled by the API.",
    ["method", "route", "status"],
)
API_REQUEST_DURATION = Histogram(
    "docproc_api_request_duration_seconds",
    "API request latency in seconds.",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
API_ERRORS = Counter(
    "docproc_api_errors_total",
    "API responses with status >= 500.",
    ["route"],
)
JOBS_SUBMITTED = Counter(
    "docproc_jobs_submitted_total",
    "Jobs accepted by the API.",
)
JOBS_PROCESSED = Counter(
    "docproc_worker_jobs_processed_total",
    "Jobs that reached a terminal worker outcome.",
    ["outcome"],
)
JOB_DURATION = Histogram(
    "docproc_worker_job_duration_seconds",
    "Worker job processing duration in seconds.",
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)
JOB_FAILURES = Counter(
    "docproc_worker_job_failures_total",
    "Worker job failures, including retries.",
    ["kind"],
)
QUEUE_DEPTH = Gauge(
    "docproc_queue_depth",
    "Number of jobs waiting in the Redis queue.",
)
WORKER_UP = Gauge(
    "docproc_worker_up",
    "1 when the worker process is running its consume loop.",
)
WORKER_IN_FLIGHT = Gauge(
    "docproc_worker_in_flight_jobs",
    "Jobs currently being processed by this worker.",
)


def metrics_payload() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
