import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import carry_over  # noqa: E402


class Resp:
    def __init__(self, status, body=b"", data=None):
        self.status_code, self.content, self._data = status, body, data

    def json(self):
        return self._data


def make_site(tmp_path):
    (tmp_path / "editions").mkdir()
    (tmp_path / "edition.json").write_text(json.dumps({"edition_id": "e3"}))
    (tmp_path / "editions" / "index.json").write_text(json.dumps({"editions": ["e3", "e2", "e1", "e0"]}))
    for e in ("e2", "e1", "e0"):
        (tmp_path / "editions" / f"{e}.json").write_text(json.dumps({"edition_id": e, "text_only": True}))
    return tmp_path


def remote(edition_id):
    return {"edition_id": edition_id, "topics": [{"intro_audio": {"url": f"audio/{edition_id}/intro.mp3"},
            "stories": [{"audio": {"url": f"audio/{edition_id}/s1.mp3"},
                         "images": [{"url": f"images/{edition_id}/s1.jpg"}, {"url": "https://news/x.jpg"}]},
                        {"id": "no-audio"}]}],
            "outro_audio": {"url": f"audio/{edition_id}/outro.mp3"}}


def test_copies_json_and_audio_of_recent_editions(tmp_path):
    site = make_site(tmp_path)
    calls = []

    def get(url, timeout):
        calls.append(url)
        if url.endswith("/editions/e2.json"):
            return Resp(200, data=remote("e2"))
        if url.endswith("/editions/e1.json"):
            return Resp(200, data=remote("e1"))
        if "/audio/e1/s1.mp3" in url:
            return Resp(404)  # one file missing: e1 keeps its text-only copy
        if "/audio/" in url or "/images/" in url:
            return Resp(200, body=b"mp3:" + url.encode())
        return Resp(404)

    carried = carry_over.carry_over(site, "https://x.github.io/r", keep=2, get=get)
    assert carried == ["e2"]
    assert (site / "audio/e2/s1.mp3").read_bytes() == b"mp3:https://x.github.io/r/audio/e2/s1.mp3"
    assert (site / "images/e2/s1.jpg").exists()  # our own illustrations come along
    assert not any("news/x.jpg" in c for c in calls)  # outside images are not copied
    assert json.loads((site / "editions/e2.json").read_text())["topics"][0]["intro_audio"]["url"] == "audio/e2/intro.mp3"
    assert json.loads((site / "editions/e1.json").read_text()) == {"edition_id": "e1", "text_only": True}
    assert not any("e0" in c for c in calls)  # keep=2 stops after two earlier editions
    assert not any("/editions/e3.json" in c for c in calls)  # current edition is not fetched


def test_missing_index_is_harmless(tmp_path):
    assert carry_over.carry_over(tmp_path, "https://x", keep=8, get=lambda *a, **k: Resp(500)) == []


def test_base_url_from_github_repository(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "JamieJilisen-jpg/daily-brief")
    assert carry_over.default_base_url() == "https://jamiejilisen-jpg.github.io/daily-brief"


def test_news_site_photos_are_removed(tmp_path):
    from carry_over import strip_site
    photo = {"url": "https://news.example/p.jpg", "kind": "news"}
    ours = {"url": "images/x/a.jpg", "kind": "ai"}
    ed = {"topics": [{"image": photo, "stories": [
        {"id": "a", "images": [photo], "image": photo},
        {"id": "b", "images": [ours], "image": ours},
    ]}]}
    (tmp_path / "intl/en/editions").mkdir(parents=True)
    (tmp_path / "intl/en/edition.json").write_text(json.dumps(ed))
    (tmp_path / "intl/en/editions/old.json").write_text(json.dumps(ed))
    (tmp_path / "intl/en/editions/index.json").write_text(json.dumps({"editions": ["old"]}))
    assert strip_site(tmp_path) == 4
    for f in ("edition.json", "editions/old.json"):
        e = json.loads((tmp_path / "intl/en" / f).read_text())
        a, b = e["topics"][0]["stories"]
        assert a["images"] == [] and a["image"] is None and e["topics"][0]["image"] is None
        assert b["image"] == ours
