"""Command-line interface and entry point."""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys
from pathlib import Path

from . import __version__
from .config import CrawlConfig
from .crawler import Spider

log = logging.getLogger("spider")


def _configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s \u2502 %(levelname)-7s \u2502 %(message)s",
        datefmt="%H:%M:%S",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spider", description="Elegant async recursive web crawler."
    )
    parser.add_argument("seed", help="Starting URL, e.g. https://www.sierrachart.com/")
    parser.add_argument(
        "-o", "--out", type=Path, default=Path("crawl.jsonl"),
        help="Output JSONL file (default: crawl.jsonl)",
    )
    parser.add_argument(
        "-c", "--concurrency", type=int, default=8,
        help="Concurrent workers (default: 8)",
    )
    parser.add_argument(
        "-n", "--max-pages", type=int, default=None,
        help="Stop after ~N pages (approximate)",
    )
    parser.add_argument(
        "-d", "--max-depth", type=int, default=None,
        help="Maximum link depth from the seed",
    )
    parser.add_argument(
        "--timeout", type=float, default=15.0,
        help="Per-request timeout in seconds (default: 15)",
    )
    parser.add_argument(
        "--delay", type=float, default=0.5,
        help="Min delay between requests to the same host (default: 0.5)",
    )
    parser.add_argument(
        "--no-robots", action="store_true",
        help="Ignore robots.txt (impolite; use responsibly)",
    )
    parser.add_argument(
        "--no-subdomains", action="store_true",
        help="Restrict to the exact host only",
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="Resume a previous crawl into the same output file",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Verbose (DEBUG) logging"
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"%(prog)s {__version__}"
    )
    return parser


def parse_config(argv: list[str]) -> CrawlConfig:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.verbose)

    if args.out.exists() and not args.resume:
        parser.error(
            f"output file {args.out} already exists. "
            f"Pass --resume to continue it, or choose another --out (or delete it)."
        )

    return CrawlConfig(
        seed=args.seed,
        out_path=args.out,
        concurrency=args.concurrency,
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        request_timeout=args.timeout,
        per_host_delay=args.delay,
        respect_robots=not args.no_robots,
        follow_subdomains=not args.no_subdomains,
        resume=args.resume,
    )


async def _amain(config: CrawlConfig) -> int:
    try:
        spider = Spider(config)
    except ValueError as exc:
        log.error("%s", exc)
        return 2

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, spider.request_stop)
        except NotImplementedError:
            pass  # signal handlers are unavailable on Windows

    log.info("\U0001f577  Crawling %s \u2192 %s", config.seed, config.out_path)
    stats = await spider.run()
    log.info(
        "Finished. fetched=%d  errors=%d  skipped=%d",
        stats.fetched,
        stats.errors,
        stats.skipped,
    )
    return 0 if stats.fetched > 0 else 1


def main() -> None:
    config = parse_config(sys.argv[1:])
    try:
        sys.exit(asyncio.run(_amain(config)))
    except KeyboardInterrupt:
        sys.exit(130)
