"""Per-host rate limiting: at most one request per host per ``delay`` window."""

from __future__ import annotations

import asyncio
from urllib.parse import urlparse


class HostRateLimiter:
    """Serializes and spaces out requests to the same host.

    Different hosts proceed in parallel; a single host is throttled.
    """

    def __init__(self, delay: float) -> None:
        self._delay = delay
        self._next_allowed: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._guard = asyncio.Lock()

    async def wait(self, url: str) -> None:
        if self._delay <= 0:
            return

        host = urlparse(url).netloc
        async with self._guard:
            lock = self._locks.setdefault(host, asyncio.Lock())

        async with lock:
            loop = asyncio.get_event_loop()
            now = loop.time()
            earliest = self._next_allowed.get(host, 0.0)
            if now < earliest:
                await asyncio.sleep(earliest - now)
            self._next_allowed[host] = loop.time() + self._delay
