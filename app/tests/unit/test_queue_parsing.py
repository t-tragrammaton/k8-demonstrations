import uuid

import pytest
from docproc_common.config import Settings
from docproc_common.queue import JobQueue


class DummyRedis:
    pass


def test_parse_valid_message() -> None:
    queue = JobQueue(DummyRedis(), Settings())  # type: ignore[arg-type]
    job_id = uuid.uuid4()
    assert queue.parse_message(f'{{"job_id": "{job_id}"}}') == job_id


def test_parse_malformed_json() -> None:
    queue = JobQueue(DummyRedis(), Settings())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="not valid JSON"):
        queue.parse_message("not-json")


def test_parse_missing_job_id() -> None:
    queue = JobQueue(DummyRedis(), Settings())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="missing job_id"):
        queue.parse_message('{"id": "abc"}')


def test_parse_invalid_uuid() -> None:
    queue = JobQueue(DummyRedis(), Settings())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="not a UUID"):
        queue.parse_message('{"job_id": "nope"}')
