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
            key_figure_label="rate", location="", article_ids=ids,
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

    edition = {"date": "2026-12-01", "topics": [topic]}
    generate.write_edition(edition, tmp_path)
    assert json.loads((tmp_path / "edition.json").read_text())["date"] == "2026-12-01"
    assert json.loads((tmp_path / "editions/index.json").read_text()) == {"dates": ["2026-12-01"]}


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
