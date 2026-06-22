# Perfect Spider 🕷️

An elegant, asynchronous, polite, crash-safe **recursive web crawler**. Give it a
URL and it discovers and scrapes every reachable page within that site.

## Features

- Recursive, breadth-first crawl of an entire domain (and, by default, its subdomains)
- Fast async I/O (`aiohttp`) with bounded concurrency
- **Polite by default**: respects `robots.txt` and rate-limits each host
- **Crash-safe** streaming output (JSON Lines) — kill it anytime, keep your data
- **Resumable** crawls (`--resume`)
- Smart URL canonicalization & deduplication — no infinite loops
- Skips binary / non-HTML assets automatically
- Retries transient failures with exponential backoff
- Clean, modular, type-hinted codebase with a test suite

## Requirements

- Python **3.11+**

## Installation

### With uv (recommended)

```bash
cd perfect-spider
uv sync
```

This creates a virtual environment, installs the dependencies, and registers the
`spider` command. Run it with:

```bash
uv run spider https://www.sierrachart.com/ --out sierra.jsonl --max-depth 3 -v
```

### With pip

```bash
cd perfect-spider
python -m venv .venv && source .venv/bin/activate
pip install -e .
spider https://www.sierrachart.com/ --out sierra.jsonl --max-depth 3 -v
```

## Quick start

Crawl an entire site:

```bash
spider https://www.sierrachart.com/ -o sierra.jsonl
```

Limit depth and pages while testing:

```bash
spider https://www.sierrachart.com/ -o test.jsonl -d 2 -n 50 -v
```

## Command-line reference

| Flag | Default | Description |
|------|---------|-------------|
| `seed` | — | Starting URL (required) |
| `-o, --out` | `crawl.jsonl` | Output JSONL file |
| `-c, --concurrency` | `8` | Number of concurrent workers |
| `-n, --max-pages` | none | Stop after ~N pages (approximate) |
| `-d, --max-depth` | none | Maximum link depth from the seed |
| `--timeout` | `15` | Per-request timeout (seconds) |
| `--delay` | `0.5` | Minimum delay between requests to the same host |
| `--no-robots` | off | Ignore `robots.txt` (use responsibly) |
| `--no-subdomains` | off | Restrict to the exact host only |
| `--resume` | off | Continue a previous crawl into the same file |
| `-v, --verbose` | off | DEBUG logging |
| `-V, --version` | — | Print version |

## Output format

One JSON object per line (JSON Lines). Each record:

```json
{
  "url": "https://www.sierrachart.com/",
  "final_url": "https://www.sierrachart.com/",
  "status": 200,
  "title": "Sierra Chart",
  "text": "...visible page text...",
  "html_sha256": "...",
  "content_length": 48213,
  "discovered_links": ["https://www.sierrachart.com/index.php?page=doc"],
  "depth": 0,
  "fetched_at": "2026-06-17T09:30:00+00:00",
  "error": null
}
```

Process it with anything that reads lines:

```bash
wc -l sierra.jsonl                 # count pages
jq -r '.title' sierra.jsonl        # list titles
```

```python
import json
records = [json.loads(line) for line in open("sierra.jsonl")]
```

## Resuming a crawl

If a crawl is interrupted (Ctrl+C, crash, power loss), resume it into the same file:

```bash
spider https://www.sierrachart.com/ -o sierra.jsonl --resume
```

On resume, already-fetched pages are skipped, previously discovered (but unfetched)
links are re-queued, and pages that errored last time are retried. Note: resume
resets link depth, so use `--max-depth` only with fresh crawls when you need an
exact depth bound.

## How it works

The crawler is a set of small, single-purpose components:

- **urls** — pure functions for URL canonicalization and scope checks
- **fetcher** — async HTTP with retries, timeouts, and content-type filtering
- **parser** — fast HTML parsing (`selectolax`) into title, text, links
- **frontier** — the BFS queue with deduplication and depth tracking
- **robots** — cached `robots.txt` enforcement
- **ratelimit** — per-host politeness delay
- **storage** — crash-safe JSONL writer plus the resume loader
- **crawler** — orchestration only; it knows nothing about HTTP or HTML internals
- **cli** — argument parsing and the entry point

Flow: the seed URL enters the frontier → workers pull URLs, fetch, parse, persist,
and enqueue in-scope links → repeat until the frontier drains (or a limit is hit).

## Project layout

```
perfect-spider/
├── README.md
├── pyproject.toml
├── LICENSE
├── .gitignore
├── src/spider/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   ├── config.py
│   ├── crawler.py
│   ├── fetcher.py
│   ├── frontier.py
│   ├── models.py
│   ├── parser.py
│   ├── ratelimit.py
│   ├── robots.py
│   ├── storage.py
│   └── urls.py
├── tests/
│   ├── test_urls.py
│   ├── test_parser.py
│   └── test_frontier.py
└── examples/
    └── crawl_sierrachart.sh
```

## Development

Dev tools install automatically with the project — no extra flags. `uv` manages
an isolated `.venv`, so an active conda environment is ignored.

```bash
uv sync             # installs runtime + dev tools into .venv
uv run pytest       # run the test suite
uv run ruff check . # lint
uv run mypy src     # type-check
```

Using pip instead of uv:

```bash
pip install -e .              # the package + runtime deps
pip install pytest ruff mypy  # dev tools
pytest
```

> `ModuleNotFoundError: No module named 'spider'` means pytest ran outside the
> project environment. Use `uv run pytest` (or activate `.venv`) — not a conda /
> global pytest.

## Be a good citizen

This tool obeys `robots.txt` and rate-limits by default. Crawl only sites you are
permitted to, respect each site's Terms of Service, and don't overload servers.
`--no-robots` exists for sites you own or have explicit permission to crawl.

## License

MIT. See `LICENSE`.
