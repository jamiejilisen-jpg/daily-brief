"""Finding a photo for every story.

Order of preference:
1. the photo the news feed attached to a cited article (see fetch.py),
2. the article's own preview photo (its og:image / twitter:image tag),
3. a free stock photo from Pexels that illustrates the subject, labeled as illustrative.

Pexels needs a free API key in PEXELS_API_KEY (pexels.com/api). Without it, step 3 is
skipped and the app shows its designed card for the rare story with no photo.
"""

from __future__ import annotations

import html
import re
from urllib.parse import urljoin

import httpx

from fetch import USER_AGENT

_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_PREVIEW_KEYS = ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src")


def preview_image_in_html(page: str, base_url: str) -> str | None:
    """The og:image / twitter:image URL in an article's HTML, if any (https only)."""
    found: dict[str, str] = {}
    for tag in _META.findall(page):
        attrs = {m.group(1).lower(): (m.group(2) if m.group(2) is not None else m.group(3)) for m in _ATTR.finditer(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key in _PREVIEW_KEYS and attrs.get("content"):
            found.setdefault(key, attrs["content"])
    for key in _PREVIEW_KEYS:
        if key in found:
            url = urljoin(base_url, html.unescape(found[key].strip()))
            if url.startswith("https://"):
                return url
    return None


def article_preview_image(url: str) -> str | None:
    """Download the start of an article page and read its preview photo. Never raises."""
    try:
        with httpx.stream("GET", url, headers={"User-Agent": USER_AGENT}, timeout=12, follow_redirects=True) as resp:
            if resp.status_code != 200:
                return None
            chunks, size = [], 0
            for chunk in resp.iter_bytes():
                chunks.append(chunk)
                size += len(chunk)
                if size > 400_000:  # meta tags live in <head>; no need for the whole page
                    break
            page = b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
            return preview_image_in_html(page, str(resp.url))
    except Exception:
        return None


def upgrade_thumbnail(url: str | None) -> str | None:
    """Ask image servers we know for a phone-sized version instead of a small thumbnail."""
    if not url:
        return url
    url = re.sub(r"(ichef\.bbci\.co\.uk/(?:ace|news)/(?:standard|ws)?/?)\d{2,3}/", r"\g<1>976/", url)
    url = re.sub(r"([?&]w=)\d+", r"\g<1>1440", url)  # WordPress-style resizers (The Hill, ...)
    if re.match(r"https://images\.(wsj\.net|mktw\.net)/im-\d+$", url):
        url += "?width=1280"
    return url


def pexels_photo(query: str, api_key: str, exclude: set[str] = frozenset()) -> dict | None:
    """A portrait stock photo for `query` from Pexels, with credit. Never raises."""
    try:
        resp = httpx.get(
            "https://api.pexels.com/v1/search",
            params={"query": query, "orientation": "portrait", "per_page": 5},
            headers={"Authorization": api_key},
            timeout=15,
        )
        resp.raise_for_status()
        for photo in resp.json().get("photos", []):
            src = photo.get("src", {})
            url = src.get("portrait") or src.get("large2x") or src.get("large")
            if url and url not in exclude:
                return {
                    "url": url,
                    "credit": f"{photo.get('photographer', 'Unknown')} / Pexels",
                    "article_url": photo.get("url") or "https://www.pexels.com",
                    "kind": "stock",
                }
    except Exception:
        return None
    return None
