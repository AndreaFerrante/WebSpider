"""Crash-safe JSON Lines persistence, plus the resume loader."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import aiofiles

from .models import PageRecord


class JsonlStorage:
    """Append-only JSONL writer. Each record is flushed immediately."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._file: Any = None  # aiofiles handle; typed loosely on purpose
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> "JsonlStorage":
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._file = await aiofiles.open(self._path, mode="a", encoding="utf-8")
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._file is not None:
            await self._file.flush()
            await self._file.close()

    async def write(self, record: PageRecord) -> None:
        assert self._file is not None
        async with self._lock:
            await self._file.write(record.to_json() + "\n")
            await self._file.flush()  # crash-safety beats throughput here


def load_progress(path: Path) -> tuple[set[str], list[str]]:
    """Reconstruct crawl state from an existing JSONL file.

    Returns ``(fetched, pending)`` where ``fetched`` are URLs already retrieved
    successfully, and ``pending`` are links that were discovered but not yet
    fetched. Errored pages are treated as not-fetched, so they get retried.
    """
    fetched: set[str] = set()
    discovered: set[str] = set()

    if not path.exists():
        return fetched, []

    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(record, dict):
                continue

            url = record.get("url")
            if isinstance(url, str) and not record.get("error"):
                fetched.add(url)
            for link in record.get("discovered_links") or []:
                if isinstance(link, str):
                    discovered.add(link)

    pending = [url for url in discovered if url not in fetched]
    return fetched, pending
