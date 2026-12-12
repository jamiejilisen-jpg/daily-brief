"""Offline tests: no network, no API key needed.  Run: python -m pytest tests"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fetch  # noqa: E402
import generate  # noqa: E402
from sources import SOURCES, Source  # noqa: E402

NOW = time.time()


def rss(items):
    body = "".join(
        f"<item><title>{t}</title><link>{u}</link><description>&lt;p&gt;{d}&lt;/p&gt;</description>"
        f"<pubDate>{time.strftime('%a, %d %b %Y %H:%M:%S GMT', time.gmtime(ts))}</pubDate></item>"
        for t, u, d, ts in items
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'.encode()


def test_parse_feed_strips_html():
    src = Source("Test", "http://x", "markets", "center", "US")
    items = fetch.parse_feed(src, rss([("Rates &amp; bonds", "http://a/1", "Fed <b>holds</b>", NOW)]))
    assert items[0]["title"] == "Rates & bonds"
    assert items[0]["summary"] == "Fed holds"


def test_fetch_all_filters_old_dedupes_and_reports_failures(monkeypatch):
    a = Source("Left Outlet", "http://l", "world", "left", "UK")
    b = Source("Right Outlet", "http://r", "world", "right", "US")
    c = Source("Broken", "http://b", "world", "center", "US")
    feeds = {
        "http://l": [("Summit ends", "http://l/1", "d", NOW - 3600), ("Old story", "http://l/2", "d", NOW - 5 * 86400)],
        "http://r": [("Summit ends!", "http://r/1", "d", NOW - 7200), ("Talks stall", "http://r/2", "d", NOW)],
    }

    def fake_download(src):
        if src.url not in feeds:
            return src, None, "HTTPError: 404"
        return src, fetch.parse_feed(src, rss(feeds[src.url])), None

    monkeypatch.setattr(fetch, "_download", fake_download)
    res = fetch.fetch_all([a, b, c], now=NOW)
    titles = [x.title for x in res.articles]
    assert titles == ["Summit ends", "Talks stall"]  # old dropped, near-duplicate dropped
    assert res.failed == {"Broken": "HTTPError: 404"}
    assert [x.id for x in res.articles] == ["A1", "A2"]


def test_build_topic_links_sources_and_flags_blindspots(tmp_path):
    left = fetch.Article("A1", Source("L", "u", "world", "lean_left", "US"), "t1", "s", "http://l", NOW)
    right = fetch.Article("A2", Source("R", "u", "world", "right", "US"), "t2", "s", "http://r", NOW)
    left2 = fetch.Article("A3", Source("L2", "u", "world", "left", "UK"), "t3", "s", "http://l2", None)
    by_id = {x.id: x for x in (left, right, left2)}

    def story(ids):
        return generate.StoryDraft(
            headline="h", summary="s", key_facts=["f"], perspectives=[generate.Perspective(viewpoint="v", held_by="w")],
            framing_note="n", unknowns=[], why_it_matters="m", narration="spoken", key_figure="4%",
            key_figure_label="rate", location="", photo_query="oil tanker", article_ids=ids,
        )

    draft = generate.TopicDraft(overview="o", intro_narration="intro", stories=[story(["A1", "A2"]), story(["A1", "A3"]), story(["A99"]), story(["A2"])])
    topic = generate.build_topic("world", draft, by_id)
    assert len(topic["stories"]) == 3  # story citing only an unknown id is dropped
    balanced, one_sided, single = topic["stories"]
    assert balanced["coverage"] == {"left": 1, "center": 0, "right": 1} and balanced["blindspot"] is None
    assert one_sided["blindspot"].startswith("None of the right-leaning")
    assert single["blindspot"].startswith("Reported by a single outlet")
    assert balanced["sources"][0]["url"] == "http://l"
    assert balanced["narration"] == "spoken" and balanced["key_figure"] == "4%" and balanced["location"] is None
    assert topic["intro_narration"] == "intro"

    edition = {"date": "2026-12-01", "edition_id": "2026-12-01-0531", "topics": [topic]}
    generate.write_edition(edition, tmp_path)
    assert json.loads((tmp_path / "edition.json").read_text())["date"] == "2026-12-01"
    assert json.loads((tmp_path / "editions/index.json").read_text()) == {"editions": ["2026-12-01-0531"]}


def test_every_topic_has_sources_from_left_and_right():
    from sources import TOPICS, lean_bucket
    for topic in TOPICS:
        buckets = {lean_bucket(s.lean) for s in SOURCES if s.topic == topic}
        assert buckets == {"left", "center", "right"}, topic


def test_image_extraction_prefers_largest_https_media():
    xml = b"""<?xml version="1.0"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>
    <item><title>One</title><link>http://a/1</link>
      <media:content url="https://img/small.jpg" medium="image" width="200"/>
      <media:content url="https://img/big.jpg" medium="image" width="1200"/></item>
    <item><title>Two</title><link>http://a/2</link><media:thumbnail url="http://insecure/t.jpg"/></item>
    <item><title>Three</title><link>http://a/3</link>
      <description>&lt;img src="https://img/inline.jpg"&gt; text</description></item>
    <item><title>Four</title><link>http://a/4</link><enclosure url="https://img/enc.png" type="image/png"/></item>
    </channel></rss>"""
    items = fetch.parse_feed(Source("T", "u", "world", "center", "US"), xml)
    assert [i["image"] for i in items] == ["https://img/big.jpg", None, "https://img/inline.jpg", "https://img/enc.png"]


def test_pick_image_prefers_center_outlet():
    left = fetch.Article("A1", Source("L", "u", "world", "left", "US"), "t", "s", "http://l", NOW, "https://img/l.jpg")
    center = fetch.Article("A2", Source("C", "u", "world", "center", "UK"), "t", "s", "http://c", NOW, "https://img/c.jpg")
    none = fetch.Article("A3", Source("R", "u", "world", "right", "US"), "t", "s", "http://r", NOW, None)
    assert generate.pick_image([left, center])["credit"] == "C"
    assert generate.pick_image([left, none])["url"] == "https://img/l.jpg"
    assert generate.pick_image([none]) is None



# ---------- photos ----------

import images  # noqa: E402


def test_preview_image_in_html_reads_og_and_twitter_tags():
    page = """<html><head><meta name="twitter:image" content="https://x/tw.jpg">
    <meta content='https://x/og.jpg?a=1&amp;b=2' property='og:image'></head>"""
    assert images.preview_image_in_html(page, "https://site/a") == "https://x/og.jpg?a=1&b=2"
    assert images.preview_image_in_html('<meta property="og:image" content="/img/p.jpg">', "https://site/a/b") == "https://site/img/p.jpg"
    assert images.preview_image_in_html('<meta property="og:image" content="http://insecure/p.jpg">', "https://s") is None
    assert images.preview_image_in_html("<p>no tags</p>", "https://s") is None


def test_pick_image_uses_article_preview_center_first():
    left = fetch.Article("A1", Source("L", "u", "world", "left", "US"), "t", "s", "http://l", NOW)
    center = fetch.Article("A2", Source("C", "u", "world", "center", "UK"), "t", "s", "http://c", NOW)
    img = generate.pick_image([left, center], lambda url: f"https://img/{url[-1]}.jpg")
    assert img == {"url": "https://img/c.jpg", "credit": "C", "article_url": "http://c", "kind": "news"}
    assert generate.pick_image([left], lambda url: None) is None


def test_collect_images_one_per_outlet_preview_first_and_upgraded():
    def art(i, name, lean, feed_img):
        return fetch.Article(f"A{i}", Source(name, "u", "world", lean, "US"), "t", "s", f"http://a/{i}", NOW, feed_img)

    cited = [
        art(1, "Left", "left", "https://ichef.bbci.co.uk/ace/standard/240/x.jpg"),
        art(2, "Left", "left", "https://img/left-second.jpg"),  # same outlet: skipped
        art(3, "Center", "center", "https://img/center-feed.jpg"),
        art(4, "Right", "right", None),
        art(5, "Other", "center", None),
    ]
    previews = {"http://a/3": "https://img/center-og.jpg", "http://a/4": "https://img/right-og.jpg"}
    photos = generate.collect_images(cited, lambda url: previews.get(url))
    assert [(p["credit"], p["url"]) for p in photos] == [
        ("Center", "https://img/center-og.jpg"),  # preview beats feed thumbnail, center first
        ("Left", "https://ichef.bbci.co.uk/ace/standard/976/x.jpg"),  # small BBC thumbnail upgraded
        ("Right", "https://img/right-og.jpg"),
    ]


def test_finish_images_fills_gaps_with_stock_and_sets_topic_photo():
    news = {"url": "https://n/1.jpg", "credit": "BBC", "article_url": "x", "kind": "news"}
    topics = [{"id": "world", "stories": [
        {"id": "w1", "photo_query": "harbor", "image": None},
        {"id": "w2", "photo_query": "skyline", "image": news},
        {"id": "w3", "photo_query": None, "image": None},
    ]}]
    calls = []

    def stock(query, exclude):
        calls.append((query, set(exclude)))
        return {"url": f"https://p/{query}.jpg", "credit": "Ann / Pexels", "article_url": "p", "kind": "stock"}

    generate.finish_images(topics, stock=stock)
    stories = topics[0]["stories"]
    assert stories[0]["image"]["kind"] == "stock" and stories[2]["image"] is None
    assert calls == [("harbor", {"https://n/1.jpg"})]
    assert topics[0]["image"] == news  # intro prefers a real news photo


def test_finish_images_without_key_changes_nothing_but_topic_photo():
    topics = [{"id": "t", "stories": [{"id": "s", "photo_query": "x", "image": None}]}]
    generate.finish_images(topics)
    assert topics[0]["stories"][0]["image"] is None and topics[0]["image"] is None



# ---------- several editions a day ----------

from datetime import datetime, timezone  # noqa: E402


def test_edition_names_follow_dutch_clock():
    winter_morning = generate.edition_names(datetime(2026, 12, 2, 4, 40, tzinfo=timezone.utc))
    assert winter_morning == {"date": "2026-12-02", "edition_id": "2026-12-02-0540", "edition_label": "Morning edition"}
    assert generate.edition_names(datetime(2026, 12, 2, 10, 40, tzinfo=timezone.utc))["edition_label"] == "Midday edition"
    assert generate.edition_names(datetime(2026, 12, 2, 16, 40, tzinfo=timezone.utc))["edition_label"] == "Evening edition"
    # Late evening UTC is already the next day in the Netherlands.
    assert generate.edition_names(datetime(2026, 12, 2, 23, 30, tzinfo=timezone.utc))["date"] == "2026-12-03"


def test_earlier_headlines_only_from_same_day(tmp_path):
    previous = {"date": "2026-12-02", "topics": [{"id": "world", "stories": [{"headline": "Talks resume"}]}]}
    (tmp_path / "edition.json").write_text(json.dumps(previous))
    assert generate.earlier_headlines(tmp_path, "2026-12-02") == {"world": ["Talks resume"]}
    previous["topics"][0]["stories"][0]["photo_query"] = "conference table"
    (tmp_path / "edition.json").write_text(json.dumps(previous))
    assert generate.earlier_headlines(tmp_path, "2026-12-02") == {"world": ["Talks resume [picture: conference table]"]}
    assert generate.earlier_headlines(tmp_path, "2026-12-03") == {}
    assert generate.earlier_headlines(tmp_path / "missing", "2026-12-02") == {}


def test_earlier_headlines_reach_the_prompt():
    sent = {}

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            class M:
                stop_reason = "end_turn"
                parsed_output = None
            return M()

    class Client:
        class beta:
            class messages:
                @staticmethod
                def stream(**kwargs):
                    sent.update(kwargs)
                    return Stream()

    article = fetch.Article("A1", Source("L", "u", "world", "left", "US"), "t", "s", "http://l", NOW)
    generate.draft_topic(Client(), "world", [article], earlier=["Talks resume"])
    prompt = sent["messages"][0]["content"]
    assert "- Talks resume" in prompt and "new since then" in prompt


def _fake_client(replies, calls):
    """A client whose stream() returns the queued replies in order and records each call."""
    class Stream:
        def __init__(self, reply):
            self.reply = reply
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def get_final_message(self):
            return self.reply

    class Client:
        class beta:
            class messages:
                @staticmethod
                def stream(**kwargs):
                    calls.append(kwargs)
                    return Stream(replies.pop(0))
    return Client()


def _reply(text, model):
    class U:
        input_tokens, output_tokens = 1000, 500
        cache_read_input_tokens = cache_creation_input_tokens = 0
    class M:
        stop_reason = "end_turn"
        parsed_output = text
        usage = U()
    M.model = model
    return M()


def _topic():
    return {"id": "markets", "overview": "o", "intro_narration": "i",
            "stories": [{"id": "markets-1", "headline": "h", "summary": "s", "key_facts": [], "perspectives": [],
                         "framing_note": "", "unknowns": [], "why_it_matters": ""}]}


def _text(ids):
    return generate.TopicText(overview="o", intro_narration="i", stories=[
        generate.StoryText(id=i, headline="h", summary="s", key_facts=[], perspectives=[], framing_note="",
                           unknowns=[], why_it_matters="", narration="n", key_figure="", key_figure_label="",
                           location="") for i in ids])


def test_translation_uses_cheap_model_without_fallback_beta():
    generate.USAGE.clear()
    calls = []
    client = _fake_client([_reply(_text(["markets-1"]), "claude-haiku-5-5")], calls)
    assert generate.translate_topic(client, _topic(), "en", "nl") is not None
    assert len(calls) == 1 and calls[0]["model"] == generate.TRANSLATE_MODEL
    assert "fallbacks" not in calls[0] and "betas" not in calls[0]
    assert generate.usage_report()["estimated_usd"] > 0


def test_incomplete_cheap_translation_falls_back_to_main_model():
    calls = []
    client = _fake_client([_reply(_text([]), "claude-haiku-5-5"),
                           _reply(_text(["markets-1"]), "claude-opus-5-5")], calls)
    assert generate.translate_topic(client, _topic(), "en", "nl") is not None
    assert [c["model"] for c in calls] == [generate.TRANSLATE_MODEL, generate.MODEL]
    assert calls[1]["fallbacks"] == "default"
