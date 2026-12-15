"""Regions, languages and translation."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import carry_over  # noqa: E402
import fetch  # noqa: E402
import generate  # noqa: E402
import illustrate  # noqa: E402
import tts  # noqa: E402
from sources import REGIONS, SOURCES, TOPIC_TITLES, TOPICS, Source, lean_bucket, region_of  # noqa: E402


def test_every_topic_has_feeds_titles_and_a_region():
    for region, cfg in REGIONS.items():
        for topic in cfg["topics"]:
            assert region_of(topic) == region
            assert set(TOPIC_TITLES[topic]) == {"en", "nl"}
            assert any(s.topic == topic for s in SOURCES), topic
    assert TOPICS["nl-news"] == "Algemeen" and TOPICS["markets"] == "Markets"


def story_draft(ids):
    return generate.StoryDraft(
        headline="Kabinet presenteert plan", summary="s", key_facts=["f"],
        perspectives=[generate.Perspective(viewpoint="v", held_by="w")], framing_note="n", unknowns=[],
        why_it_matters="m", narration="Gesproken tekst.", key_figure="4,5%", key_figure_label="rente",
        location="Den Haag", photo_query="government building", article_ids=ids)


def dutch_topic():
    art = fetch.Article("A1", Source("NOS", "u", "nl-news", "center", "NL"), "t", "s", "http://nos", None)
    draft = generate.TopicDraft(overview="o", intro_narration="i", stories=[story_draft(["A1"])])
    return generate.build_topic("nl-news", draft, {"A1": art})


def test_dutch_topic_uses_dutch_titles_and_blindspot_text():
    topic = dutch_topic()
    assert (topic["title"], topic["short_title"]) == ("Algemeen", "Algemeen")
    assert topic["stories"][0]["id"] == "nl-news-1"
    assert topic["stories"][0]["blindspot"] == generate.BLINDSPOTS["nl"]["single"]


def test_edition_labels_per_language():
    from datetime import datetime, timezone
    t = datetime(2026, 12, 9, 16, 40, tzinfo=timezone.utc)
    assert generate.edition_names(t, "nl")["edition_label"] == "Avondeditie"
    assert generate.edition_names(t, "en")["edition_label"] == "Evening edition"


def test_translation_replaces_words_but_keeps_sources_and_pictures(monkeypatch):
    topic = dutch_topic()
    topic["stories"][0]["images"] = [{"url": "images/nl/x/nl-news-1.jpg", "kind": "ai"}]
    edition = {"date": "2026-12-09", "edition_id": "2026-12-09-1731", "generated_at": "2026-12-09T16:40:00+00:00",
               "region": "nl", "language": "nl", "channel": "nl-nl", "topics": [topic], "diagnostics": {}}

    def fake_translate(client, t, source, target):
        assert (source, target) == ("nl", "en")
        s = t["stories"][0]
        return generate.TopicText(overview="Overview", intro_narration="Intro", stories=[generate.StoryText(
            id=s["id"], headline="Cabinet presents plan", summary="S", key_facts=["F"],
            perspectives=[generate.Perspective(viewpoint="V", held_by="W")], framing_note="N", unknowns=[],
            why_it_matters="M", narration="Spoken text.", key_figure="4.5%", key_figure_label="interest rate",
            location="The Hague")])

    monkeypatch.setattr(generate, "translate_topic", fake_translate)
    with ThreadPoolExecutor(2) as pool:
        en = generate.translate_edition(None, edition, "en", pool)
    t = en["topics"][0]; s = t["stories"][0]
    assert (en["language"], en["channel"], en["edition_label"]) == ("en", "nl-en", "Evening edition")
    assert (t["title"], t["short_title"]) == ("General", "General")
    assert (s["headline"], s["key_figure"], s["location"]) == ("Cabinet presents plan", "4.5%", "The Hague")
    assert s["blindspot"] == generate.BLINDSPOTS["en"]["single"]
    assert s["sources"] == topic["stories"][0]["sources"] and s["images"] == topic["stories"][0]["images"]
    assert edition["topics"][0]["stories"][0]["headline"] == "Kabinet presenteert plan"  # original untouched


def test_failed_translation_is_never_published_in_the_wrong_language(monkeypatch):
    topic = dutch_topic()
    edition = {"date": "d", "edition_id": "e", "generated_at": "2026-12-09T05:00:00+00:00", "region": "nl",
               "language": "nl", "channel": "nl-nl", "topics": [topic], "diagnostics": {}}
    monkeypatch.setattr(generate, "translate_topic", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
    with ThreadPoolExecutor(1) as pool:
        assert generate.translate_edition(None, edition, "en", pool) is None  # keep the previous edition

    second = json.loads(json.dumps(topic))
    second["id"] = "nl-sport"
    edition["topics"] = [topic, second]
    calls = iter([RuntimeError("x"), None])
    def flaky(client, t, source, target):
        result = next(calls)
        if isinstance(result, Exception):
            raise result
        return generate.TopicText(overview="o", intro_narration="i", stories=[])
    monkeypatch.setattr(generate, "translate_topic", flaky)
    with ThreadPoolExecutor(1) as pool:
        en = generate.translate_edition(None, edition, "en", pool)
    assert [t["id"] for t in en["topics"]] == ["nl-sport"]
    assert en["diagnostics"]["untranslated_topics_left_out"] == ["nl-news"]


def test_dutch_voices_follow_the_presenters(monkeypatch):
    for k in ("TTS_VOICE_A_NL", "TTS_VOICE_B_NL"):
        monkeypatch.delenv(k, raising=False)
    google = tts.Google(api_key="k")
    assert tts.voices_for_language(google, tts.GOOGLE_DEFAULT_VOICES, "nl") == (
        "nl-NL-Chirp3-HD-Kore", "nl-NL-Chirp3-HD-Charon")
    assert tts.voices_for_language(google, tts.GOOGLE_DEFAULT_VOICES, "en") == tts.GOOGLE_DEFAULT_VOICES
    monkeypatch.setenv("TTS_VOICE_A_NL", "x"); monkeypatch.setenv("TTS_VOICE_B_NL", "y")
    assert tts.voices_for_language(google, tts.GOOGLE_DEFAULT_VOICES, "nl") == ("x", "y")


def test_audio_goes_in_a_channel_folder(tmp_path):
    class P:
        def synthesize(self, text, voice):
            return b"x"
    e = {"date": "d", "edition_id": "2026-12-09-1731", "channel": "nl-nl",
         "topics": [{"id": "nl-news", "stories": [{"id": "nl-news-1", "narration": "Tekst."}]}]}
    tts.add_audio(e, tmp_path, P(), ("a", "b"))
    assert e["topics"][0]["stories"][0]["audio"]["url"] == "audio/nl-nl/2026-12-09-1731/nl-news-1.mp3"


def test_illustrations_are_shared_with_the_translation(tmp_path, monkeypatch):
    import io
    from PIL import Image

    def png():
        b = io.BytesIO(); Image.new("RGB", (800, 1400)).save(b, "PNG"); return b.getvalue()

    for lang in ("nl", "en"):
        folder = tmp_path / "nl" / lang
        (folder / "editions").mkdir(parents=True)
        e = {"date": "d", "edition_id": "e1", "region": "nl", "language": lang,
             "topics": [{"id": "nl-news", "stories": [{"id": "nl-news-1", "photo_query": "dike"}]}]}
        (folder / "edition.json").write_text(json.dumps(e))

    class Gen:
        def __init__(self, *a):
            pass

        def generate(self, prompt):
            return png()

    monkeypatch.setattr(illustrate, "Gemini", Gen)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(sys, "argv", ["illustrate.py", "--site", str(tmp_path), "--channel", "nl/nl", "--also", "nl/en"])
    illustrate.main()
    en = json.loads((tmp_path / "nl/en/edition.json").read_text())
    assert en["topics"][0]["stories"][0]["image"]["url"] == "images/nl/e1/nl-news-1.jpg"
    assert (tmp_path / "nl/en/editions/e1.json").exists()


def test_carry_over_per_channel(tmp_path):
    folder = tmp_path / "nl" / "nl"
    (folder / "editions").mkdir(parents=True)
    (folder / "edition.json").write_text(json.dumps({"edition_id": "e2"}))
    (folder / "editions" / "index.json").write_text(json.dumps({"editions": ["e2", "e1"]}))
    urls = []

    class R:
        def __init__(self, status, data=None, body=b""):
            self.status_code, self._d, self.content = status, data, body

        def json(self):
            return self._d

    def get(url, timeout):
        urls.append(url)
        if url.endswith("/nl/nl/editions/e1.json"):
            return R(200, {"edition_id": "e1", "topics": [{"stories": [{"audio": {"url": "audio/nl-nl/e1/x.mp3"}}]}]})
        return R(200, body=b"mp3")

    assert carry_over.carry_over(tmp_path, "https://h/r", 8, get=get, channel="nl/nl") == ["e1"]
    assert urls[0] == "https://h/r/nl/nl/editions/e1.json"
    assert (tmp_path / "audio/nl-nl/e1/x.mp3").exists()


def test_dutch_feeds_cover_left_center_and_right():
    for topic in ("nl-news", "nl-economy"):
        buckets = {lean_bucket(s.lean) for s in SOURCES if s.topic == topic}
        assert buckets == {"left", "center", "right"}, topic


def test_dutch_news_is_published_in_dutch_only():
    assert REGIONS["nl"]["translate_to"] == []
    assert REGIONS["intl"]["translate_to"] == ["nl"]
