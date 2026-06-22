"""Perfect Spider: an elegant, async, recursive web crawler."""

from __future__ import annotations

from .config import CrawlConfig
from .crawler import Spider

__version__ = "2.1.0"
__all__ = ["CrawlConfig", "Spider", "__version__"]
