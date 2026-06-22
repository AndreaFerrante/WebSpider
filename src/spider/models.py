"""Domain models — small, immutable value objects."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class CrawlTarget:
    """An item awaiting fetch in the frontier."""

    url: str
    depth: int


@dataclass(slots=True)
class PageRecord:
    """A single scraped page, ready for persistence."""

    url: str
    final_url: str
    status: int
    title: str
    text: str
    html_sha256: str
    content_length: int
    discovered_links: list[str]
    depth: int
    fetched_at: str
    error: str | None = None

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


@dataclass(slots=True)
class Stats:
    """Running tallies for a crawl."""

    fetched: int = 0
    errors: int = 0
    skipped: int = 0
