"""Async HTTP fetching with retries, timeouts, and content negotiation."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import aiohttp
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

MAX_BODY_BYTES = 10 * 1024 * 1024  # 10 MB safety cap


class TransientFetchError(Exception):
    """A retryable failure (5xx, connection drop, timeout)."""


@dataclass(slots=True)
class FetchResult:
    final_url: str
    status: int
    text: str
    content_type: str

    @property
    def has_html(self) -> bool:
        return bool(self.text)


def _retry_after_seconds(value: str | None) -> float | None:
    """Parse a Retry-After header (delta-seconds or HTTP-date) into seconds."""
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


class Fetcher:
    """Fetches a single URL, returning decoded HTML or an empty body."""

    def __init__(self, session: aiohttp.ClientSession, timeout: float) -> None:
        self._session = session
        self._timeout = aiohttp.ClientTimeout(total=timeout)

    @retry(
        retry=retry_if_exception_type(TransientFetchError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4.0),
        reraise=True,
    )
    async def fetch(self, url: str) -> FetchResult:
        try:
            async with self._session.get(
                url, timeout=self._timeout, allow_redirects=True
            ) as resp:
                if resp.status == 429 or 500 <= resp.status < 600:
                    delay = _retry_after_seconds(resp.headers.get("Retry-After"))
                    if delay:
                        await asyncio.sleep(min(delay, 30.0))
                    raise TransientFetchError(f"retryable status {resp.status}")

                ctype = (
                    resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
                )
                if not (ctype.startswith("text/html") or "xhtml" in ctype):
                    return FetchResult(str(resp.url), resp.status, "", ctype)

                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.content.iter_chunked(65536):
                    chunks.append(chunk)
                    total += len(chunk)
                    if total >= MAX_BODY_BYTES:
                        break
                text = b"".join(chunks).decode(resp.charset or "utf-8", errors="replace")
                return FetchResult(str(resp.url), resp.status, text, ctype)

        except (
            aiohttp.ClientConnectionError,
            aiohttp.ClientPayloadError,
            asyncio.TimeoutError,
        ) as exc:
            raise TransientFetchError(str(exc)) from exc
