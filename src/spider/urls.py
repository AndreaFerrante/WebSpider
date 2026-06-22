"""Pure URL helpers: canonicalization, scope checks, content heuristics.

Everything here is deterministic and side-effect free, so it is trivial to test.
"""

from __future__ import annotations

from pathlib import PurePosixPath
from urllib.parse import urldefrag, urljoin, urlparse, urlunparse

DEFAULT_PORTS: dict[str, int] = {"http": 80, "https": 443}

_SKIP_SCHEMES = frozenset(
    {"mailto", "tel", "sms", "javascript", "data", "ftp", "file"}
)

_NON_HTML_SUFFIXES = frozenset(
    {
        ".pdf", ".zip", ".tar", ".gz", ".tgz", ".rar", ".7z",
        ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico", ".bmp",
        ".mp3", ".mp4", ".avi", ".mov", ".wmv", ".webm", ".ogg", ".wav", ".flac",
        ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".css", ".js", ".mjs", ".json", ".xml", ".rss", ".atom",
        ".exe", ".dmg", ".pkg", ".deb", ".rpm", ".msi",
    }
)


def host_of(url: str) -> str:
    """Lowercase hostname, or '' if absent."""
    return (urlparse(url).hostname or "").lower()


def normalize(raw: str, base: str | None = None) -> str | None:
    """Canonicalize a URL for deduplication.

    Resolves against ``base``, drops the fragment, lowercases scheme/host,
    removes default ports, and ensures a non-empty path. Returns ``None`` for
    URLs that should never be crawled (non-http(s), unparseable, no host).
    """
    try:
        absolute = urljoin(base, raw) if base else raw
        absolute, _ = urldefrag(absolute)
        parts = urlparse(absolute)
    except (ValueError, TypeError):
        return None

    scheme = parts.scheme.lower()
    if scheme in _SKIP_SCHEMES or scheme not in {"http", "https"}:
        return None

    host = (parts.hostname or "").lower()
    if not host:
        return None

    try:
        port = parts.port
    except ValueError:
        return None

    if port is None or port == DEFAULT_PORTS.get(scheme):
        netloc = host
    else:
        netloc = f"{host}:{port}"

    path = parts.path or "/"
    return urlunparse((scheme, netloc, path, parts.params, parts.query, ""))


def is_probably_html(url: str) -> bool:
    """Heuristic: reject URLs whose path extension is clearly non-HTML."""
    suffix = PurePosixPath(urlparse(url).path).suffix.lower()
    return suffix not in _NON_HTML_SUFFIXES


def _strip_www(host: str) -> str:
    """Remove a leading 'www.' prefix (correctly — not via str.lstrip)."""
    return host[4:] if host.startswith("www.") else host


def in_scope(url: str, root_host: str, *, include_subdomains: bool) -> bool:
    """True if ``url`` belongs to the site rooted at ``root_host``.

    ``example.com`` and ``www.example.com`` are treated as the same site.
    """
    host = host_of(url)
    if not host:
        return False

    root = _strip_www(root_host.lower())
    if include_subdomains:
        return host == root or host.endswith("." + root) or _strip_www(host) == root
    return _strip_www(host) == root
