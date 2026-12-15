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
    Source("BBC Top Stories", "https://feeds.bbci.co.uk/news/rss.xml", "general", "center", "UK"),
    Source("Sky News", "https://feeds.skynews.com/feeds/rss/home.xml", "general", "center", "UK"),
    Source("DW Top Stories", "https://rss.dw.com/rdf/rss-en-top", "general", "center", "EU"),
    Source("The Hill", "https://thehill.com/feed/", "general", "center", "US"),
    Source("NYT Home", "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml", "general", "lean_left", "US"),
    Source("NPR News", "https://feeds.npr.org/1001/rss.xml", "general", "lean_left", "US"),
    Source("CBS News", "https://www.cbsnews.com/latest/rss/main", "general", "lean_left", "US"),
    Source("Fox News", "https://moxie.foxnews.com/google-publisher/latest.xml", "general", "right", "US"),
    Source("New York Post", "https://nypost.com/feed/", "general", "lean_right", "US"),
    Source("The Telegraph", "https://www.telegraph.co.uk/news/rss.xml", "general", "lean_right", "UK"),
    Source("Washington Examiner", "https://www.washingtonexaminer.com/feed", "general", "right", "US"),
    Source("France 24", "https://www.france24.com/en/rss", "general", "center", "EU"),
    Source("The Hill Politics", "https://thehill.com/homenews/feed/", "politics", "center", "US"),
    Source("Politico", "https://rss.politico.com/politics-news.xml", "politics", "lean_left", "US"),
    Source("NYT Politics", "https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml", "politics", "lean_left", "US"),
    Source("NPR Politics", "https://feeds.npr.org/1014/rss.xml", "politics", "lean_left", "US"),
    Source("CBS Politics", "https://www.cbsnews.com/latest/rss/politics", "politics", "lean_left", "US"),
    Source("Fox News Politics", "https://moxie.foxnews.com/google-publisher/politics.xml", "politics", "right", "US"),
    Source("New York Post Politics", "https://nypost.com/politics/feed/", "politics", "lean_right", "US"),
    Source("Washington Examiner Politics", "https://www.washingtonexaminer.com/section/politics/feed", "politics", "right", "US"),
    Source("BBC Politics", "https://feeds.bbci.co.uk/news/politics/rss.xml", "politics", "center", "UK"),
    Source("Sky News Politics", "https://feeds.skynews.com/feeds/rss/politics.xml", "politics", "center", "UK"),
    Source("The Telegraph Politics", "https://www.telegraph.co.uk/politics/rss.xml", "politics", "lean_right", "UK"),
    Source("Washington Times Politics", "https://www.washingtontimes.com/rss/headlines/news/politics/", "politics", "lean_right", "US"),
    Source("NOS Politiek", "https://feeds.nos.nl/nosnieuwspolitiek", "nl-politics", "center", "NL"),
    Source("NU.nl Politiek", "https://www.nu.nl/rss/Politiek", "nl-politics", "center", "NL"),
    Source("AD Politiek", "https://www.ad.nl/politiek/rss.xml", "nl-politics", "center", "NL"),
    Source("De Telegraaf Politiek", "https://www.telegraaf.nl/nieuws/politiek/rss", "nl-politics", "lean_right", "NL"),
    Source("EW Politiek", "https://www.ewmagazine.nl/politiek/feed/", "nl-politics", "right", "NL"),
    Source("de Volkskrant Politiek", "https://www.volkskrant.nl/politiek/rss.xml", "nl-politics", "lean_left", "NL"),
    Source("Trouw Politiek", "https://www.trouw.nl/politiek/rss.xml", "nl-politics", "lean_left", "NL"),
    Source("NRC Politiek", "https://www.nrc.nl/sectie/politiek/rss/", "nl-politics", "lean_left", "NL"),
    Source("Het Parool Politiek", "https://www.parool.nl/politiek/rss.xml", "nl-politics", "left", "NL"),
    Source("RTL Nieuws Politiek", "https://www.rtlnieuws.nl/nieuws/politiek/rss.xml", "nl-politics", "center", "NL"),
    Source("Wynia's Week", "https://www.wyniasweek.nl/feed/", "nl-politics", "right", "NL"),
    Source("De Groene Amsterdammer", "https://www.groene.nl/feed", "nl-politics", "left", "NL"),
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
