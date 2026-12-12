"""Compact provenance envelope shared by all tools."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any


def source(
    provider: str, url: str, record_id: str | None = None, *, license_note: str | None = None
) -> dict[str, Any]:
    return {
        "source_id": f"{provider}:{record_id or 'query'}",
        "provider": provider,
        "canonical_url": url,
        "record_id": record_id,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "published_at": None,
        "data_as_of": None,
        "license_note": license_note,
    }


def envelope(
    data: Any, sources: list[dict[str, Any]] | None = None, warnings: list[str] | None = None
) -> dict[str, Any]:
    result = {
        "schema_version": "1.0",
        "status": "ok",
        "data": data,
        "sources": sources or [],
        "warnings": warnings or [],
        "pagination": {"next_cursor": None},
        "meta": {"retrieved_at": datetime.now(UTC).isoformat(), "truncated": False},
    }
    _cap(result)
    return result


def _cap(result: dict[str, Any], max_bytes: int = 12_000) -> None:
    """Keep ordinary outputs compact while preserving sources and explicit truncation."""

    def size() -> int:
        return len(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    while size() > max_bytes and isinstance(result["data"], list) and result["data"]:
        result["data"].pop()
        result["meta"]["truncated"] = True
    while size() > max_bytes and isinstance(result["data"], dict):
        strings = [
            (len(value.encode("utf-8")), key)
            for key, value in result["data"].items()
            if isinstance(value, str) and len(value) > 100
        ]
        if not strings:
            break
        _, key = max(strings)
        value = result["data"][key]
        result["data"][key] = value[: max(100, int(len(value) * 0.75))]
        result["meta"]["truncated"] = True
    if size() > max_bytes:
        result["data"] = {
            "truncated": True,
            "notice": "Response exceeded the 12 KB compact-output limit.",
        }
        result["warnings"].append("Some fields were omitted to preserve the response-size limit.")
        result["meta"]["truncated"] = True
