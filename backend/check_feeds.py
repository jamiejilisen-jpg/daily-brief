"""Check which RSS feeds work from where this runs (e.g. GitHub's servers). No AI, no cost.

    python check_feeds.py              # every feed in sources.py, plus the candidates below
"""

from __future__ import annotations

import sys

from fetch import _download
from sources import SOURCES, Source

# Possible additions, tested alongside the current feeds. Lean labels are approximate
# (AllSides / Ad Fontes style), as in sources.py.
CANDIDATES = [
    Source("CNN World", "http://rss.cnn.com/rss/edition_world.rss", "world", "lean_left", "US"),
    Source("CNN Business", "http://rss.cnn.com/rss/money_latest.rss", "markets", "lean_left", "US"),
    Source("CNN Tech", "http://rss.cnn.com/rss/edition_technology.rss", "tech", "lean_left", "US"),
    Source("HuffPost World", "https://www.huffpost.com/section/world-news/feed", "world", "left", "US"),
    Source("Vox", "https://www.vox.com/rss/index.xml", "world", "left", "US"),
    Source("The Guardian Technology", "https://www.theguardian.com/uk/technology/rss", "tech", "left", "UK"),
    Source("Washington Times World", "https://www.washingtontimes.com/rss/headlines/news/world/", "world", "lean_right", "US"),
    Source("Washington Times Business", "https://www.washingtontimes.com/rss/headlines/news/business-economy/", "markets", "lean_right", "US"),
    Source("Washington Times Tech", "https://www.washingtontimes.com/rss/headlines/culture/technology/", "tech", "lean_right", "US"),
    Source("Washington Examiner", "https://www.washingtonexaminer.com/feed", "world", "lean_right", "US"),
    Source("The Telegraph World", "https://www.telegraph.co.uk/news/world/rss.xml", "world", "lean_right", "UK"),
    Source("The Telegraph Business", "https://www.telegraph.co.uk/business/rss.xml", "markets", "lean_right", "UK"),
    Source("The Telegraph Technology", "https://www.telegraph.co.uk/technology/rss.xml", "tech", "lean_right", "UK"),
    Source("National Review", "https://www.nationalreview.com/feed/", "world", "right", "US"),
    Source("Reason", "https://reason.com/feed/", "tech", "lean_right", "US"),
    Source("The Daily Signal", "https://www.dailysignal.com/feed/", "world", "right", "US"),
    Source("Sky News World", "https://feeds.skynews.com/feeds/rss/world.xml", "world", "center", "UK"),
    Source("Sky News Business", "https://feeds.skynews.com/feeds/rss/business.xml", "markets", "center", "UK"),
    Source("Sky News Technology", "https://feeds.skynews.com/feeds/rss/technology.xml", "tech", "center", "UK"),
]


def main() -> int:
    from concurrent.futures import ThreadPoolExecutor

    groups = [("CURRENT", SOURCES), ("CANDIDATE", CANDIDATES)]
    with ThreadPoolExecutor(max_workers=12) as pool:
        for label, sources in groups:
            for source, items, error in pool.map(_download, sources):
                status = f"OK {len(items):3d} items" if items else f"FAIL {error}"
                print(f"{label:9} {source.topic:7} {source.lean:10} {source.name:28} {status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
