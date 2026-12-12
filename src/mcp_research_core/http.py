"""Small bounded async HTTP helpers with fixed provider endpoints."""

from __future__ import annotations

import asyncio
import random
from typing import Any

import httpx

TIMEOUT = httpx.Timeout(connect=5, read=20, write=10, pool=5)
LIMITS = httpx.Limits(max_connections=8, max_keepalive_connections=4)


async def request_json(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    json_body: dict[str, Any] | None = None,
    max_bytes: int = 2_000_000,
) -> Any:
    """Fetch JSON from a fixed provider URL with a short transient retry budget."""
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(
                timeout=TIMEOUT, limits=LIMITS, follow_redirects=False
            ) as client:
                response = await client.request(
                    method, url, params=params, headers=headers, json=json_body
                )
                response.raise_for_status()
                if len(response.content) > max_bytes:
                    raise ValueError("provider response exceeded configured size limit")
                return response.json()
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else 0
            if attempt == 2 or (status and status not in {429, 500, 502, 503, 504}):
                raise
            retry_after = (
                exc.response.headers.get("Retry-After")
                if isinstance(exc, httpx.HTTPStatusError)
                else None
            )
            try:
                delay = (
                    min(float(retry_after), 5.0)
                    if retry_after
                    else 0.25 * (2**attempt) + random.random() * 0.1
                )
            except ValueError:
                delay = 0.5
            await asyncio.sleep(delay)
    raise RuntimeError("unreachable retry state")


async def request_text(url: str, *, max_bytes: int = 20_000_000) -> bytes:
    """Fetch bounded binary/text content from a fixed provider URL."""
    async with httpx.AsyncClient(timeout=TIMEOUT, limits=LIMITS, follow_redirects=False) as client:
        response = await client.get(url)
        response.raise_for_status()
        if len(response.content) > max_bytes:
            raise ValueError("provider response exceeded configured size limit")
        return response.content
