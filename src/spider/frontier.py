"""The crawl frontier: a deduplicating BFS queue with depth limiting."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

from .models import CrawlTarget


class Frontier:
    """A bounded-by-depth queue that never enqueues the same URL twice.

    No locks are needed: under asyncio's single-threaded model, the check and
    insert below run without an intervening ``await``, so they are atomic.
    """

    def __init__(self, max_depth: int | None = None) -> None:
        self._queue: asyncio.Queue[CrawlTarget] = asyncio.Queue()
        self._seen: set[str] = set()
        self._max_depth = max_depth

    def prime(self, urls: Iterable[str]) -> None:
        """Mark URLs as already-seen (used when resuming)."""
        self._seen.update(urls)

    def mark_seen(self, url: str) -> bool:
        """Record a URL as seen without enqueueing it.

        Returns True if newly added, False if already known. Used to dedupe
        redirect targets so the same final page is never saved twice.
        """
        if url in self._seen:
            return False
        self._seen.add(url)
        return True

    async def add(self, target: CrawlTarget) -> bool:
        if self._max_depth is not None and target.depth > self._max_depth:
            return False
        if target.url in self._seen:
            return False
        self._seen.add(target.url)
        await self._queue.put(target)
        return True

    async def get(self) -> CrawlTarget:
        return await self._queue.get()

    def task_done(self) -> None:
        self._queue.task_done()

    async def join(self) -> None:
        await self._queue.join()

    @property
    def seen_count(self) -> int:
        return len(self._seen)
