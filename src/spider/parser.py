"""HTML parsing via selectolax (a fast C-backed parser)."""

from __future__ import annotations

from dataclasses import dataclass

from selectolax.parser import HTMLParser

from .urls import is_probably_html, normalize

_DROP_TAGS = ("script", "style", "noscript", "template")


@dataclass(slots=True)
class ParsedPage:
    title: str
    text: str
    links: list[str]


def parse(html: str, base_url: str) -> ParsedPage:
    """Extract the title, visible text, and de-duplicated outbound links."""
    tree = HTMLParser(html)

    for tag in _DROP_TAGS:
        for node in tree.css(tag):
            node.decompose()

    title_node = tree.css_first("title")
    title = title_node.text(strip=True) if title_node else ""

    body = tree.body
    text = body.text(separator=" ", strip=True) if body else ""

    seen: set[str] = set()
    links: list[str] = []
    for anchor in tree.css("a[href]"):
        href = anchor.attributes.get("href")
        if not href:
            continue
        norm = normalize(href, base=base_url)
        if norm and is_probably_html(norm) and norm not in seen:
            seen.add(norm)
            links.append(norm)

    return ParsedPage(title=title, text=text, links=links)
