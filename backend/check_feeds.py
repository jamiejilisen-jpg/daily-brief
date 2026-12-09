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
    Source('NOS Algemeen', 'https://feeds.nos.nl/nosnieuwsalgemeen', 'nl-news', 'center', 'NL'),
    Source('NOS Binnenland', 'https://feeds.nos.nl/nosnieuwsbinnenland', 'nl-news', 'center', 'NL'),
    Source('NOS Politiek', 'https://feeds.nos.nl/nosnieuwspolitiek', 'nl-news', 'center', 'NL'),
    Source('NU.nl Algemeen', 'https://www.nu.nl/rss/Algemeen', 'nl-news', 'center', 'NL'),
    Source('NU.nl Politiek', 'https://www.nu.nl/rss/Politiek', 'nl-news', 'center', 'NL'),
    Source('RTL Nieuws', 'https://www.rtlnieuws.nl/rss.xml', 'nl-news', 'center', 'NL'),
    Source('De Telegraaf', 'https://www.telegraaf.nl/rss', 'nl-news', 'lean_right', 'NL'),
    Source('De Telegraaf Nieuws', 'https://www.telegraaf.nl/nieuws/rss', 'nl-news', 'lean_right', 'NL'),
    Source('AD Binnenland', 'https://www.ad.nl/binnenland/rss.xml', 'nl-news', 'center', 'NL'),
    Source('AD Home', 'https://www.ad.nl/home/rss.xml', 'nl-news', 'center', 'NL'),
    Source('de Volkskrant', 'https://www.volkskrant.nl/voorpagina/rss.xml', 'nl-news', 'lean_left', 'NL'),
    Source('de Volkskrant Nieuws', 'https://www.volkskrant.nl/nieuws-achtergrond/rss.xml', 'nl-news', 'lean_left', 'NL'),
    Source('Trouw', 'https://www.trouw.nl/voorpagina/rss.xml', 'nl-news', 'lean_left', 'NL'),
    Source('Trouw Politiek', 'https://www.trouw.nl/politiek/rss.xml', 'nl-news', 'lean_left', 'NL'),
    Source('Het Parool', 'https://www.parool.nl/voorpagina/rss.xml', 'nl-news', 'left', 'NL'),
    Source('NRC', 'https://www.nrc.nl/rss/', 'nl-news', 'lean_left', 'NL'),
    Source('EW', 'https://www.ewmagazine.nl/feed/', 'nl-news', 'right', 'NL'),
    Source('DutchNews.nl', 'https://www.dutchnews.nl/feed/', 'nl-news', 'center', 'NL'),
    Source('NL Times', 'https://nltimes.nl/rss', 'nl-news', 'center', 'NL'),
    Source('BNR Nieuws', 'https://www.bnr.nl/rss', 'nl-economy', 'center', 'NL'),
    Source('NOS Economie', 'https://feeds.nos.nl/nosnieuwseconomie', 'nl-economy', 'center', 'NL'),
    Source('NU.nl Economie', 'https://www.nu.nl/rss/Economie', 'nl-economy', 'center', 'NL'),
    Source('De Telegraaf Financieel', 'https://www.telegraaf.nl/financieel/rss', 'nl-economy', 'lean_right', 'NL'),
    Source('AD Geld', 'https://www.ad.nl/geld/rss.xml', 'nl-economy', 'center', 'NL'),
    Source('de Volkskrant Economie', 'https://www.volkskrant.nl/economie/rss.xml', 'nl-economy', 'lean_left', 'NL'),
    Source('NRC Economie', 'https://www.nrc.nl/sectie/economie/rss/', 'nl-economy', 'lean_left', 'NL'),
    Source('FD', 'https://fd.nl/?rss', 'nl-economy', 'center', 'NL'),
    Source('Trouw Economie', 'https://www.trouw.nl/economie/rss.xml', 'nl-economy', 'lean_left', 'NL'),
    Source('NOS Sport', 'https://feeds.nos.nl/nossportalgemeen', 'nl-sport', 'center', 'NL'),
    Source('NOS Voetbal', 'https://feeds.nos.nl/nosvoetbal', 'nl-sport', 'center', 'NL'),
    Source('NU.nl Sport', 'https://www.nu.nl/rss/Sport', 'nl-sport', 'center', 'NL'),
    Source('De Telegraaf Sport', 'https://www.telegraaf.nl/sport/rss', 'nl-sport', 'lean_right', 'NL'),
    Source('AD Sport', 'https://www.ad.nl/sport/rss.xml', 'nl-sport', 'center', 'NL'),
    Source('de Volkskrant Sport', 'https://www.volkskrant.nl/sport/rss.xml', 'nl-sport', 'lean_left', 'NL'),
    Source('Voetbalzone', 'https://www.voetbalzone.nl/rss/rss.xml', 'nl-sport', 'center', 'NL'),
    Source('Voetbal International', 'https://www.vi.nl/rss', 'nl-sport', 'center', 'NL'),
    Source('BBC Sport', 'https://feeds.bbci.co.uk/sport/rss.xml', 'sport', 'center', 'UK'),
    Source('ESPN', 'https://www.espn.com/espn/rss/news', 'sport', 'center', 'US'),
    Source('Sky Sports', 'https://www.skysports.com/rss/12040', 'sport', 'center', 'UK'),
    Source('CBS Sports', 'https://www.cbssports.com/rss/headlines/', 'sport', 'center', 'US'),
    Source('Yahoo Sports', 'https://sports.yahoo.com/rss/', 'sport', 'center', 'US'),
    Source('The Athletic', 'https://www.nytimes.com/athletic/rss/news/', 'sport', 'lean_left', 'US'),
    Source('DW Sports', 'https://rss.dw.com/rdf/rss-en-sports', 'sport', 'center', 'EU'),
    Source('Fox Sports', 'https://www.foxsports.com/rss', 'sport', 'right', 'US'),
    Source('New York Post Sports', 'https://nypost.com/sports/feed/', 'sport', 'lean_right', 'US'),
    Source('CNN Sport', 'http://rss.cnn.com/rss/edition_sport.rss', 'sport', 'lean_left', 'US'),
    Source('Al Jazeera Sport', 'https://www.aljazeera.com/xml/rss/all.xml', 'sport', 'lean_left', 'Middle East'),
    Source('France 24 Sport', 'https://www.france24.com/en/sport/rss', 'sport', 'center', 'EU'),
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
