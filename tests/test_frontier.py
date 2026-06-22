import asyncio

from spider.frontier import Frontier
from spider.models import CrawlTarget


def test_dedup():
    async def scenario() -> None:
        frontier = Frontier()
        assert await frontier.add(CrawlTarget("https://x.com/a", 0)) is True
        assert await frontier.add(CrawlTarget("https://x.com/a", 0)) is False
        assert frontier.seen_count == 1

    asyncio.run(scenario())


def test_max_depth():
    async def scenario() -> None:
        frontier = Frontier(max_depth=1)
        assert await frontier.add(CrawlTarget("https://x.com/a", 1)) is True
        assert await frontier.add(CrawlTarget("https://x.com/b", 2)) is False

    asyncio.run(scenario())


def test_prime_marks_urls_seen():
    async def scenario() -> None:
        frontier = Frontier()
        frontier.prime(["https://x.com/done"])
        assert await frontier.add(CrawlTarget("https://x.com/done", 0)) is False

    asyncio.run(scenario())
