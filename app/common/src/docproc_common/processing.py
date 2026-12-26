import hashlib
import json
import time
from typing import Any


class PermanentProcessingError(Exception):
    """The document cannot be processed even after retries."""


class TransientProcessingError(Exception):
    """The document may succeed on a later attempt."""


def sha256_text(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def process_document(
    *,
    document_name: str,
    content: str,
    content_type: str,
    delay_ms: int = 0,
) -> dict[str, Any]:
    if delay_ms:
        time.sleep(delay_ms / 1000)

    if "__PERMANENT_FAIL__" in content:
        raise PermanentProcessingError("document contains a permanent failure marker")
    if "__TRANSIENT_FAIL__" in content:
        raise TransientProcessingError("document contains a transient failure marker")

    words = content.split()
    lines = content.splitlines() or [content]
    result: dict[str, Any] = {
        "document_name": document_name,
        "content_type": content_type,
        "sha256": sha256_text(content),
        "character_count": len(content),
        "word_count": len(words),
        "line_count": len(lines),
        "preview": content[:160],
    }

    if content_type == "application/json":
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise PermanentProcessingError(f"invalid JSON document: {exc.msg}") from exc
        result["json_type"] = type(parsed).__name__
        if isinstance(parsed, dict):
            result["json_keys"] = sorted(parsed.keys())[:50]
        elif isinstance(parsed, list):
            result["json_length"] = len(parsed)

    return result
