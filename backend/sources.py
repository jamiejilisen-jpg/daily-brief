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
    topic: str  # a key of TOPICS, e.g. "markets" or "nl-sport"
    lean: str  # left | lean_left | center | lean_right | right
    region: str  # US | UK | EU | Middle East | Asia ...


# News regions. Each is written in its own language and then translated into the others,
# so readers choose the language and the countries separately.
LANGUAGES = {"en": "English", "nl": "Dutch"}

# "translate_to": extra languages the region is published in. Dutch news is Dutch-only.
REGIONS = {
    "intl": {"language": "en", "topics": ["markets", "world", "tech", "sport"], "translate_to": ["nl"]},
    "nl": {"language": "nl", "topics": ["nl-news", "nl-economy", "nl-sport"], "translate_to": []},
}

# Full and short (tab) titles per language.
TOPIC_TITLES = {
    "markets": {"en": ("Markets & Economy", "Markets"), "nl": ("Markten & Economie", "Markten")},
    "world": {"en": ("Geopolitics & World", "World"), "nl": ("Geopolitiek & Wereld", "Wereld")},
    "tech": {"en": ("Tech & Science", "Tech"), "nl": ("Tech & Wetenschap", "Tech")},
    "sport": {"en": ("World Sport", "Sport"), "nl": ("Sport wereldwijd", "Sport")},
    "nl-news": {"en": ("The Netherlands", "Netherlands"), "nl": ("Nederland", "Nederland")},
    "nl-economy": {"en": ("Dutch Economy", "NL Economy"), "nl": ("Economie", "Economie")},
    "nl-sport": {"en": ("Dutch Sport", "NL Sport"), "nl": ("Sport in Nederland", "Sport NL")},
}

# Title of each topic in its region's own language (used when writing the briefing).
TOPICS = {
    topic: TOPIC_TITLES[topic][region["language"]][0]
    for region in REGIONS.values()
    for topic in region["topics"]
}


def region_of(topic: str) -> str:
    return next(r for r, cfg in REGIONS.items() if topic in cfg["topics"])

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
    # --- World sport ---
    Source("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml", "sport", "center", "UK"),
    Source("Sky Sports", "https://www.skysports.com/rss/12040", "sport", "center", "UK"),
    Source("CBS Sports", "https://www.cbssports.com/rss/headlines/", "sport", "center", "US"),
    Source("Yahoo Sports", "https://sports.yahoo.com/rss/", "sport", "center", "US"),
    Source("The Athletic", "https://www.nytimes.com/athletic/rss/news/", "sport", "lean_left", "US"),
    Source("CNN Sport", "http://rss.cnn.com/rss/edition_sport.rss", "sport", "lean_left", "US"),
    Source("New York Post Sports", "https://nypost.com/sports/feed/", "sport", "lean_right", "US"),
    Source("DW Sports", "https://rss.dw.com/rdf/rss-en-sports", "sport", "center", "EU"),
    Source("France 24 Sport", "https://www.france24.com/en/sport/rss", "sport", "center", "EU"),
    # --- Netherlands (Dutch-language). Lean labels are approximate: there is no AllSides
    # equivalent for Dutch media, so these follow common Dutch media-landscape descriptions.
    Source("NOS Binnenland", "https://feeds.nos.nl/nosnieuwsbinnenland", "nl-news", "center", "NL"),
    Source("NOS Politiek", "https://feeds.nos.nl/nosnieuwspolitiek", "nl-news", "center", "NL"),
    Source("NU.nl", "https://www.nu.nl/rss/Algemeen", "nl-news", "center", "NL"),
    Source("RTL Nieuws", "https://www.rtlnieuws.nl/rss.xml", "nl-news", "center", "NL"),
    Source("AD Binnenland", "https://www.ad.nl/binnenland/rss.xml", "nl-news", "center", "NL"),
    Source("De Telegraaf", "https://www.telegraaf.nl/nieuws/rss", "nl-news", "lean_right", "NL"),
    Source("EW", "https://www.ewmagazine.nl/feed/", "nl-news", "right", "NL"),
    Source("de Volkskrant", "https://www.volkskrant.nl/nieuws-achtergrond/rss.xml", "nl-news", "lean_left", "NL"),
    Source("Trouw", "https://www.trouw.nl/politiek/rss.xml", "nl-news", "lean_left", "NL"),
    Source("NRC", "https://www.nrc.nl/rss/", "nl-news", "lean_left", "NL"),
    Source("Het Parool", "https://www.parool.nl/voorpagina/rss.xml", "nl-news", "left", "NL"),
    # --- Dutch economy ---
    Source("NOS Economie", "https://feeds.nos.nl/nosnieuwseconomie", "nl-economy", "center", "NL"),
    Source("NU.nl Economie", "https://www.nu.nl/rss/Economie", "nl-economy", "center", "NL"),
    Source("FD", "https://fd.nl/?rss", "nl-economy", "center", "NL"),
    Source("AD Geld", "https://www.ad.nl/geld/rss.xml", "nl-economy", "center", "NL"),
    Source("De Telegraaf Financieel", "https://www.telegraaf.nl/financieel/rss", "nl-economy", "lean_right", "NL"),
    Source("de Volkskrant Economie", "https://www.volkskrant.nl/economie/rss.xml", "nl-economy", "lean_left", "NL"),
    Source("NRC Economie", "https://www.nrc.nl/sectie/economie/rss/", "nl-economy", "lean_left", "NL"),
    Source("Trouw Economie", "https://www.trouw.nl/economie/rss.xml", "nl-economy", "lean_left", "NL"),
    # --- Dutch sport ---
    Source("NOS Sport", "https://feeds.nos.nl/nossportalgemeen", "nl-sport", "center", "NL"),
    Source("NOS Voetbal", "https://feeds.nos.nl/nosvoetbal", "nl-sport", "center", "NL"),
    Source("NU.nl Sport", "https://www.nu.nl/rss/Sport", "nl-sport", "center", "NL"),
    Source("AD Sport", "https://www.ad.nl/sport/rss.xml", "nl-sport", "center", "NL"),
    Source("Voetbal International", "https://www.vi.nl/rss", "nl-sport", "center", "NL"),
    Source("De Telegraaf Sport", "https://www.telegraaf.nl/sport/rss", "nl-sport", "lean_right", "NL"),
    Source("de Volkskrant Sport", "https://www.volkskrant.nl/sport/rss.xml", "nl-sport", "lean_left", "NL"),
]


def lean_bucket(lean: str) -> str:
    """Collapse the 5-point scale to left / center / right for display."""
    if lean in ("left", "lean_left"):
        return "left"
    if lean in ("right", "lean_right"):
        return "right"
    return "center"
