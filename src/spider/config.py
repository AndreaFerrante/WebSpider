"""Crawl configuration — every tunable setting in one immutable place."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class CrawlConfig:
    """All knobs for a single crawl run."""

    seed: str
    out_path: Path
    concurrency: int = 8
    max_pages: int | None = None
    max_depth: int | None = None
    request_timeout: float = 15.0
    per_host_delay: float = 0.5
    user_agent: str = "PerfectSpider/2.1 (+https://example.invalid/bot)"
    respect_robots: bool = True
    follow_subdomains: bool = True
    resume: bool = False
