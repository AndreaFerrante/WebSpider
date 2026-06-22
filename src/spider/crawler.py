"""The Spider: pure orchestration over the focused components."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, timezone

import aiohttp

from . import urls
from .config import CrawlConfig
from .fetcher import Fetcher
from .frontier import Frontier
from .models import CrawlTarget, PageRecord, Stats
from .parser import parse as parse_html
from .ratelimit import HostRateLimiter
from .robots import RobotsPolicy
from .storage import JsonlStorage, load_progress

log = logging.getLogger("spider")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Spider:
    """Coordinates fetching, parsing, persistence, and traversal."""

    def __init__(self, config: CrawlConfig) -> None:
        seed = urls.normalize(config.seed)
        if not seed:
            raise ValueError(f"Invalid seed URL: {config.seed!r}")
        self.cfg = config
        self._seed = seed
        self._root_host = urls.host_of(seed)
        self._stop = asyncio.Event()
        self.stats = Stats()

    def request_stop(self) -> None:
        if not self._stop.is_set():
            log.warning("Stop requested — finishing in-flight work, then exiting.")
            self._stop.set()

    def _in_scope(self, url: str) -> bool:
        return urls.in_scope(
            url, self._root_host, include_subdomains=self.cfg.follow_subdomains
        )

    async def run(self) -> Stats:
        connector = aiohttp.TCPConnector(
            limit=self.cfg.concurrency * 2,
            ttl_dns_cache=300,
            enable_cleanup_closed=True,
        )
        headers = {
            "User-Agent": self.cfg.user_agent,
            "Accept": "text/html,application/xhtml+xml",
        }
        frontier = Frontier(self.cfg.max_depth)

        async with aiohttp.ClientSession(connector=connector, headers=headers) as session:
            fetcher = Fetcher(session, self.cfg.request_timeout)
            robots = (
                RobotsPolicy(session, self.cfg.user_agent)
                if self.cfg.respect_robots
                else None
            )
            limiter = HostRateLimiter(self.cfg.per_host_delay)

            await self._seed_frontier(frontier)

            async with JsonlStorage(self.cfg.out_path) as storage:
                workers = [
                    asyncio.create_task(
                        self._worker(i, frontier, fetcher, robots, limiter, storage)
                    )
                    for i in range(self.cfg.concurrency)
                ]
                drain = asyncio.create_task(frontier.join())
                stop = asyncio.create_task(self._stop.wait())

                _, pending = await asyncio.wait(
                    {drain, stop}, return_when=asyncio.FIRST_COMPLETED
                )
                for worker in workers:
                    worker.cancel()
                for task in pending:
                    task.cancel()
                await asyncio.gather(*workers, drain, stop, return_exceptions=True)

        return self.stats

    async def _seed_frontier(self, frontier: Frontier) -> None:
        if not self.cfg.resume:
            await frontier.add(CrawlTarget(self._seed, depth=0))
            return

        fetched, pending = load_progress(self.cfg.out_path)
        frontier.prime(fetched)
        if fetched:
            log.info(
                "Resuming: %d pages already fetched, %d links queued.",
                len(fetched),
                len(pending),
            )
        for url in pending:
            await frontier.add(CrawlTarget(url, depth=0))
        if self._seed not in fetched:
            await frontier.add(CrawlTarget(self._seed, depth=0))

    async def _worker(
        self,
        wid: int,
        frontier: Frontier,
        fetcher: Fetcher,
        robots: RobotsPolicy | None,
        limiter: HostRateLimiter,
        storage: JsonlStorage,
    ) -> None:
        while not self._stop.is_set():
            try:
                target = await asyncio.wait_for(frontier.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue  # frontier.join() is the real termination signal

            try:
                await self._handle(target, fetcher, robots, limiter, storage, frontier)
            except Exception:
                log.exception("Worker %d failed on %s", wid, target.url)
                self.stats.errors += 1
            finally:
                frontier.task_done()

            if self.cfg.max_pages and self.stats.fetched >= self.cfg.max_pages:
                self.request_stop()

    async def _handle(
        self,
        target: CrawlTarget,
        fetcher: Fetcher,
        robots: RobotsPolicy | None,
        limiter: HostRateLimiter,
        storage: JsonlStorage,
        frontier: Frontier,
    ) -> None:
        if not self._in_scope(target.url) or not urls.is_probably_html(target.url):
            self.stats.skipped += 1
            return

        if robots and not await robots.allowed(target.url):
            log.debug("robots.txt disallows %s", target.url)
            self.stats.skipped += 1
            return

        await limiter.wait(target.url)

        try:
            result = await fetcher.fetch(target.url)
        except Exception as exc:
            log.warning("\u2717 %s \u2014 %s", target.url, exc)
            self.stats.errors += 1
            await storage.write(self._error_record(target, str(exc)))
            return

        if not result.has_html:
            self.stats.skipped += 1
            return

        if result.final_url != target.url and not frontier.mark_seen(result.final_url):
            self.stats.skipped += 1
            return

        parsed = parse_html(result.text, base_url=result.final_url)
        digest = hashlib.sha256(result.text.encode("utf-8", "replace")).hexdigest()

        await storage.write(
            PageRecord(
                url=target.url,
                final_url=result.final_url,
                status=result.status,
                title=parsed.title,
                text=parsed.text,
                html_sha256=digest,
                content_length=len(result.text),
                discovered_links=parsed.links,
                depth=target.depth,
                fetched_at=_now(),
            )
        )
        self.stats.fetched += 1
        log.info(
            "\u2713 depth=%d  links=%-3d  %s", target.depth, len(parsed.links), target.url
        )

        for link in parsed.links:
            if self._in_scope(link):
                await frontier.add(CrawlTarget(link, depth=target.depth + 1))

    def _error_record(self, target: CrawlTarget, error: str) -> PageRecord:
        return PageRecord(
            url=target.url,
            final_url=target.url,
            status=0,
            title="",
            text="",
            html_sha256="",
            content_length=0,
            discovered_links=[],
            depth=target.depth,
            fetched_at=_now(),
            error=error,
        )
