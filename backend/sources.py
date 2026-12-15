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
    "intl": {"language": "en", "topics": ["general", "politics", "sport", "markets", "world", "tech"],
             "translate_to": ["nl"]},
    "nl": {"language": "nl", "topics": ["nl-news", "nl-politics", "nl-sport", "nl-economy"], "translate_to": []},
}

# Full and short (tab) titles per language.
TOPIC_TITLES = {
# Topics with the same short title share one tab in the app (e.g. Dutch and international sport).
    "general": {"en": ("General", "General"), "nl": ("Algemeen", "Algemeen")},
    "politics": {"en": ("Politics", "Politics"), "nl": ("Politiek", "Politiek")},
    "sport": {"en": ("Sport", "Sport"), "nl": ("Sport", "Sport")},
    "markets": {"en": ("Markets", "Markets"), "nl": ("Markten", "Markten")},
    "world": {"en": ("World", "World"), "nl": ("Wereld", "Wereld")},
    "tech": {"en": ("Tech", "Tech"), "nl": ("Tech", "Tech")},
    "nl-news": {"en": ("General", "General"), "nl": ("Algemeen", "Algemeen")},
    "nl-politics": {"en": ("Politics", "Politics"), "nl": ("Politiek", "Politiek")},
    "nl-sport": {"en": ("Sport", "Sport"), "nl": ("Sport", "Sport")},
    "nl-economy": {"en": ("Markets", "Markets"), "nl": ("Markten", "Markten")},
}

# What each topic covers, so topics don't repeat each other's stories.
TOPIC_FOCUS = {
    "general": "This is the general section: the day's most important news that is not mainly about "
               "politics, the economy, international relations, technology or sport, such as society, "
               "health, crime and justice, weather, disasters, transport and culture.",
    "politics": "Cover government, elections, parliaments and policy, mainly in the United States and "
                "the United Kingdom. International diplomacy belongs to the World section.",
    "markets": "Cover markets, companies, the economy and economic policy.",
    "world": "Cover international affairs: diplomacy, conflicts and major events between or in other countries.",
    "tech": "Cover technology and science.",
    "sport": "Cover sport.",
    "nl-news": "Dit is de algemene rubriek over Nederland: het belangrijkste binnenlandse nieuws dat niet "
               "vooral over politiek, economie of sport gaat, zoals samenleving, zorg, misdaad en "
               "rechtspraak, weer, verkeer en cultuur.",
    "nl-politics": "Behandel de Nederlandse politiek: kabinet, Tweede en Eerste Kamer, partijen, "
                   "verkiezingen, gemeenten en beleid.",
    "nl-economy": "Behandel de Nederlandse economie, bedrijven, geldzaken en de beurs.",
    "nl-sport": "Behandel sport, met nadruk op Nederlandse sporters en competities.",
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
    # --- General (top stories) ---
    Source("BBC Top Stories", "https://feeds.bbci.co.uk/news/rss.xml", "general", "center", "UK"),
    Source("Sky News", "https://feeds.skynews.com/feeds/rss/home.xml", "general", "center", "UK"),
    Source("DW Top Stories", "https://rss.dw.com/rdf/rss-en-top", "general", "center", "EU"),
    Source("France 24", "https://www.france24.com/en/rss", "general", "center", "EU"),
    Source("NYT Home", "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml", "general", "lean_left", "US"),
    Source("NPR News", "https://feeds.npr.org/1001/rss.xml", "general", "lean_left", "US"),
    Source("CBS News", "https://www.cbsnews.com/latest/rss/main", "general", "lean_left", "US"),
    Source("Fox News", "https://moxie.foxnews.com/google-publisher/latest.xml", "general", "right", "US"),
    Source("New York Post", "https://nypost.com/feed/", "general", "lean_right", "US"),
    Source("The Telegraph", "https://www.telegraph.co.uk/news/rss.xml", "general", "lean_right", "UK"),
    Source("Washington Examiner", "https://www.washingtonexaminer.com/feed", "general", "right", "US"),
    # --- Politics ---
    Source("The Hill Politics", "https://thehill.com/homenews/feed/", "politics", "center", "US"),
    Source("BBC Politics", "https://feeds.bbci.co.uk/news/politics/rss.xml", "politics", "center", "UK"),
    Source("Sky News Politics", "https://feeds.skynews.com/feeds/rss/politics.xml", "politics", "center", "UK"),
    Source("Politico", "https://rss.politico.com/politics-news.xml", "politics", "lean_left", "US"),
    Source("NYT Politics", "https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml", "politics", "lean_left", "US"),
    Source("CBS Politics", "https://www.cbsnews.com/latest/rss/politics", "politics", "lean_left", "US"),
    Source("Fox News Politics", "https://moxie.foxnews.com/google-publisher/politics.xml", "politics", "right", "US"),
    Source("New York Post Politics", "https://nypost.com/politics/feed/", "politics", "lean_right", "US"),
    Source("Washington Examiner Politics", "https://www.washingtonexaminer.com/section/politics/feed", "politics", "right", "US"),
    Source("The Telegraph Politics", "https://www.telegraph.co.uk/politics/rss.xml", "politics", "lean_right", "UK"),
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
    Source("NU.nl", "https://www.nu.nl/rss/Algemeen", "nl-news", "center", "NL"),
    Source("RTL Nieuws", "https://www.rtlnieuws.nl/rss.xml", "nl-news", "center", "NL"),
    Source("AD Binnenland", "https://www.ad.nl/binnenland/rss.xml", "nl-news", "center", "NL"),
    Source("De Telegraaf", "https://www.telegraaf.nl/nieuws/rss", "nl-news", "lean_right", "NL"),
    Source("EW", "https://www.ewmagazine.nl/feed/", "nl-news", "right", "NL"),
    Source("de Volkskrant", "https://www.volkskrant.nl/nieuws-achtergrond/rss.xml", "nl-news", "lean_left", "NL"),
    Source("NRC", "https://www.nrc.nl/rss/", "nl-news", "lean_left", "NL"),
    Source("Het Parool", "https://www.parool.nl/voorpagina/rss.xml", "nl-news", "left", "NL"),
    # --- Dutch economy ---
    # --- Dutch politics ---
    Source("NOS Politiek", "https://feeds.nos.nl/nosnieuwspolitiek", "nl-politics", "center", "NL"),
    Source("NU.nl Politiek", "https://www.nu.nl/rss/Politiek", "nl-politics", "center", "NL"),
    Source("AD Politiek", "https://www.ad.nl/politiek/rss.xml", "nl-politics", "center", "NL"),
    Source("RTL Nieuws Politiek", "https://www.rtlnieuws.nl/nieuws/politiek/rss.xml", "nl-politics", "center", "NL"),
    Source("EW Politiek", "https://www.ewmagazine.nl/politiek/feed/", "nl-politics", "right", "NL"),
    Source("de Volkskrant Politiek", "https://www.volkskrant.nl/politiek/rss.xml", "nl-politics", "lean_left", "NL"),
    Source("Trouw Politiek", "https://www.trouw.nl/politiek/rss.xml", "nl-politics", "lean_left", "NL"),
    Source("Het Parool Politiek", "https://www.parool.nl/politiek/rss.xml", "nl-politics", "left", "NL"),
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
