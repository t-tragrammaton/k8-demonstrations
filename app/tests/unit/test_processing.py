import pytest
from docproc_common.processing import (
    PermanentProcessingError,
    TransientProcessingError,
    process_document,
    sha256_text,
)
from docproc_common.schemas import JobCreateRequest


def test_process_plain_text_counts_words_and_lines() -> None:
    result = process_document(
        document_name="notes.txt",
        content="hello world\nsecond line",
        content_type="text/plain",
    )
    assert result["word_count"] == 4
    assert result["line_count"] == 2
    assert result["sha256"] == sha256_text("hello world\nsecond line")


def test_process_json_extracts_keys() -> None:
    result = process_document(
        document_name="payload.json",
        content='{"b": 2, "a": 1}',
        content_type="application/json",
    )
    assert result["json_type"] == "dict"
    assert result["json_keys"] == ["a", "b"]


def test_invalid_json_is_permanent_failure() -> None:
    with pytest.raises(PermanentProcessingError):
        process_document(
            document_name="bad.json",
            content="{not-json",
            content_type="application/json",
        )


def test_transient_marker_raises() -> None:
    with pytest.raises(TransientProcessingError):
        process_document(
            document_name="retry.txt",
            content="please __TRANSIENT_FAIL__",
            content_type="text/plain",
        )


def test_permanent_marker_raises() -> None:
    with pytest.raises(PermanentProcessingError):
        process_document(
            document_name="fail.txt",
            content="please __PERMANENT_FAIL__",
            content_type="text/plain",
        )


def test_blank_document_name_rejected() -> None:
    with pytest.raises(ValueError):
        JobCreateRequest(document_name="   ", content="hello")


def test_unsupported_content_type_rejected() -> None:
    with pytest.raises(ValueError):
        JobCreateRequest(
            document_name="notes.txt",
            content="hello",
            content_type="application/pdf",
        )
