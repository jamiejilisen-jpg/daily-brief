"""Check which RSS feeds work from where this runs (e.g. GitHub's servers). No AI, no cost.

    python check_feeds.py              # every feed in sources.py, plus the candidates below
"""

from __future__ import annotations

import sys

from fetch import _download
from sources import SOURCES, Source

# Possible additions, tested alongside the current feeds. Lean labels are approximate
# (AllSides / Ad Fontes style), as in sources.py.
CANDIDATES: list[Source] = [
    # Add feeds here to test them before putting them in sources.py.
]


def main() -> int:
    from concurrent.futures import ThreadPoolExecutor

    groups = [("CURRENT", SOURCES), ("CANDIDATE", CANDIDATES)]
    with ThreadPoolExecutor(max_workers=12) as pool:
        for label, sources in groups:
            for source, items, error in pool.map(_download, sources):
                status = f"OK {len(items):3d} items" if items else f"FAIL {error}"
                print(f"{label:9} {source.topic:11} {source.lean:10} {source.name:28} {status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
