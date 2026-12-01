"""News sources the daily edition is built from.

Balance is the point: every topic draws on outlets from across the spectrum plus
international outlets, so the AI sees how the same event is reported differently.

`lean` is an APPROXIMATE editorial-lean label drawn from public media-bias ratings
(AllSides, Ad Fontes Media). It describes the outlet, not any single article.
Scale: left, lean_left, center, lean_right, right. Edit freely.

Feeds change URLs from time to time; the generator skips any feed that fails and
lists it in the edition's `diagnostics` so you can fix or replace it.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    topic: str  # "markets" | "world" | "tech"
    lean: str  # left | lean_left | center | lean_right | right
    region: str  # US | UK | EU | Middle East | Asia ...


TOPICS = {
    "markets": "Markets & Economy",
    "world": "Geopolitics & World",
    "tech": "Tech & Science",
}

SOURCES: list[Source] = [
    # --- Markets & economy ---
    Source("WSJ Markets", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain", "markets", "center", "US"),
    Source("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "markets", "center", "US"),
    Source("CNBC", "https://www.cnbc.com/id/10001147/device/rss/rss.html", "markets", "lean_left", "US"),
    Source("CNBC Economy", "https://www.cnbc.com/id/20910258/device/rss/rss.html", "markets", "lean_left", "US"),
    Source("Fox Business", "https://moxie.foxbusiness.com/google-publisher/markets.xml", "markets", "lean_right", "US"),
    Source("Fox Business Economy", "https://moxie.foxbusiness.com/google-publisher/economy.xml", "markets", "lean_right", "US"),
    Source("New York Post Business", "https://nypost.com/business/feed/", "markets", "lean_right", "US"),
    Source("NYT Business", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml", "markets", "lean_left", "US"),
    Source("The Telegraph Business", "https://www.telegraph.co.uk/business/rss.xml", "markets", "lean_right", "UK"),
    Source("Sky News Business", "https://feeds.skynews.com/feeds/rss/business.xml", "markets", "center", "UK"),
    Source("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "markets", "center", "UK"),
    Source("DW Business", "https://rss.dw.com/rdf/rss-en-bus", "markets", "center", "EU"),
    # --- Geopolitics & world ---
    Source("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "world", "center", "UK"),
    Source("WSJ World", "https://feeds.content.dowjones.io/public/rss/RSSWorldNews", "world", "center", "US"),
    Source("The Hill International", "https://thehill.com/policy/international/feed/", "world", "center", "US"),
    Source("DW World", "https://rss.dw.com/rdf/rss-en-world", "world", "center", "EU"),
    Source("France 24", "https://www.france24.com/en/rss", "world", "center", "EU"),
    Source("NPR World", "https://feeds.npr.org/1004/rss.xml", "world", "lean_left", "US"),
    Source("NYT World", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "world", "lean_left", "US"),
    Source("CNN World", "http://rss.cnn.com/rss/edition_world.rss", "world", "lean_left", "US"),
    Source("HuffPost World", "https://www.huffpost.com/section/world-news/feed", "world", "left", "US"),
    Source("Washington Examiner", "https://www.washingtonexaminer.com/feed", "world", "lean_right", "US"),
    Source("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "world", "lean_left", "Middle East"),
    Source("Fox News World", "https://moxie.foxnews.com/google-publisher/world.xml", "world", "right", "US"),
    Source("New York Post World", "https://nypost.com/world-news/feed/", "world", "lean_right", "US"),
    Source("South China Morning Post", "https://www.scmp.com/rss/91/feed", "world", "center", "Asia"),
    # --- Tech & science ---
    Source("BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml", "tech", "center", "UK"),
    Source("BBC Science", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "tech", "center", "UK"),
    Source("The Hill Technology", "https://thehill.com/policy/technology/feed/", "tech", "center", "US"),
    Source("ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml", "tech", "center", "US"),
    Source("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "tech", "lean_left", "US"),
    Source("The Verge", "https://www.theverge.com/rss/index.xml", "tech", "lean_left", "US"),
    Source("NYT Technology", "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml", "tech", "lean_left", "US"),
    Source("NPR Science", "https://feeds.npr.org/1007/rss.xml", "tech", "lean_left", "US"),
    Source("CNN Tech", "http://rss.cnn.com/rss/edition_technology.rss", "tech", "lean_left", "US"),
    Source("Fox News Tech", "https://moxie.foxnews.com/google-publisher/tech.xml", "tech", "right", "US"),
    Source("Fox News Science", "https://moxie.foxnews.com/google-publisher/science.xml", "tech", "right", "US"),
    Source("The Telegraph Technology", "https://www.telegraph.co.uk/technology/rss.xml", "tech", "lean_right", "UK"),
]


def lean_bucket(lean: str) -> str:
    """Collapse the 5-point scale to left / center / right for display."""
    if lean in ("left", "lean_left"):
        return "left"
    if lean in ("right", "lean_right"):
        return "right"
    return "center"
