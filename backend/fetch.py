"""Fetch and normalize articles from the RSS feeds in sources.py."""

from __future__ import annotations

import calendar
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import feedparser
import httpx

from sources import Source

USER_AGENT = "Mozilla/5.0 (compatible; DailyBriefBot/0.1; RSS reader)"
MAX_PER_SOURCE = 15
SUMMARY_CHARS = 400


@dataclass
class Article:
    id: str  # short id the model cites, e.g. "A12"
    source: Source
    title: str
    summary: str
    url: str
    published: float | None  # unix seconds
    image: str | None = None  # photo URL from the feed, if any


@dataclass
class FetchResult:
    articles: list[Article] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)  # source name -> reason
    counts: dict[str, int] = field(default_factory=dict)  # source name -> articles kept


_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


def clean_text(text: str) -> str:
    # Strip, unescape, strip again: some feeds double-escape their HTML.
    text = _TAG.sub(" ", html.unescape(_TAG.sub(" ", text or "")))
    return _SPACE.sub(" ", text).strip()


def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


def _published(entry) -> float | None:
    for key in ("published_parsed", "updated_parsed"):
        parsed = entry.get(key)
        if parsed:
            return float(calendar.timegm(parsed))
    return None


_IMG_SRC = re.compile(r"""<img[^>]+src=["']([^"']+)["']""", re.I)


def _image(entry) -> str | None:
    """Best photo URL the feed offers for an entry (https only)."""
    candidates: list[tuple[int, str]] = []
    for media in entry.get("media_content") or []:
        url, medium, mime = media.get("url", ""), media.get("medium", ""), media.get("type", "")
        if url and (medium == "image" or mime.startswith("image/") or (not medium and not mime)):
            candidates.append((int(media.get("width") or 0), url))
    for thumb in entry.get("media_thumbnail") or []:
        if thumb.get("url"):
            candidates.append((int(thumb.get("width") or 0), thumb["url"]))
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and link.get("type", "").startswith("image/") and link.get("href"):
            candidates.append((0, link["href"]))
    if not candidates:
        html_parts = [entry.get("summary", "")] + [c.get("value", "") for c in entry.get("content") or []]
        for part in html_parts:
            match = _IMG_SRC.search(part or "")
            if match:
                candidates.append((0, html.unescape(match.group(1))))
                break
    for _, url in sorted(candidates, key=lambda c: -c[0]):
        if url.startswith("https://"):
            return url
    return None


def parse_feed(source: Source, content: bytes) -> list[dict]:
    feed = feedparser.parse(content)
    items = []
    for entry in feed.entries:
        title = clean_text(entry.get("title", ""))
        url = entry.get("link", "")
        if not title or not url:
            continue
        summary = clean_text(entry.get("summary", "") or entry.get("description", ""))
        if len(summary) > SUMMARY_CHARS:
            summary = summary[:SUMMARY_CHARS].rsplit(" ", 1)[0] + "…"
        items.append(
            {"title": title, "summary": summary, "url": url, "published": _published(entry), "image": _image(entry)}
        )
    return items


def _download(source: Source) -> tuple[Source, list[dict] | None, str | None]:
    try:
        resp = httpx.get(
            source.url,
            headers={"User-Agent": USER_AGENT},
            timeout=20,
            follow_redirects=True,
        )
        resp.raise_for_status()
        items = parse_feed(source, resp.content)
        if not items:
            return source, None, "feed returned no items"
        return source, items, None
    except Exception as exc:  # one bad feed must not sink the edition
        return source, None, f"{type(exc).__name__}: {exc}"[:200]


def fetch_all(sources: list[Source], max_age_hours: float = 30, now: float | None = None) -> FetchResult:
    """Download every feed in parallel, keep recent items, drop duplicate headlines."""
    now = now or time.time()
    cutoff = now - max_age_hours * 3600
    result = FetchResult()
    seen_titles: set[str] = set()
    next_id = 1

    with ThreadPoolExecutor(max_workers=12) as pool:
        downloads = list(pool.map(_download, sources))

    for source, items, error in downloads:
        if error:
            result.failed[source.name] = error
            continue
        kept = 0
        for item in items:
            # Items without a date are kept; feeds list newest first, and we cap per source.
            if item["published"] is not None and item["published"] < cutoff:
                continue
            key = _norm_title(item["title"])
            if key in seen_titles:
                continue
            seen_titles.add(key)
            result.articles.append(
                Article(
                    id=f"A{next_id}",
                    source=source,
                    title=item["title"],
                    summary=item["summary"],
                    url=item["url"],
                    published=item["published"],
                    image=item["image"],
                )
            )
            next_id += 1
            kept += 1
            if kept >= MAX_PER_SOURCE:
                break
        result.counts[source.name] = kept
    return result
