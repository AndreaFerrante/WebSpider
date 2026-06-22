"""robots.txt enforcement, cached per host."""

from __future__ import annotations

import asyncio
import logging
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import aiohttp

log = logging.getLogger("spider.robots")


class RobotsPolicy:
    """Consults (and caches) robots.txt for each host encountered."""

    def __init__(self, session: aiohttp.ClientSession, user_agent: str) -> None:
        self._session = session
        self._user_agent = user_agent
        self._cache: dict[str, RobotFileParser] = {}
        self._lock = asyncio.Lock()

    async def allowed(self, url: str) -> bool:
        parts = urlparse(url)
        parser = await self._parser_for(parts.scheme, parts.netloc)
        return parser.can_fetch(self._user_agent, url)

    async def _parser_for(self, scheme: str, netloc: str) -> RobotFileParser:
        async with self._lock:
            cached = self._cache.get(netloc)
            if cached is not None:
                return cached

            parser = RobotFileParser()
            robots_url = f"{scheme}://{netloc}/robots.txt"
            try:
                async with self._session.get(
                    robots_url, timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        text = await resp.text(errors="replace")
                        parser.parse(text.splitlines())
                    else:
                        parser.parse([])  # nothing to disallow
            except Exception as exc:  # network error -> default to allow
                log.debug("robots.txt fetch failed for %s: %s", netloc, exc)
                parser.parse([])

            self._cache[netloc] = parser
            return parser
