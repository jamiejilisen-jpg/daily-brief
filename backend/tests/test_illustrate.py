import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import illustrate  # noqa: E402


def png(w=1536, h=2730):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (20, 40, 90)).save(buf, "PNG")
    return buf.getvalue()


class FakeGenerator:
    def __init__(self, fail_for=()):
        self.prompts, self.fail_for = [], fail_for

    def generate(self, prompt):
        self.prompts.append(prompt)
        if any(f in prompt for f in self.fail_for):
            raise RuntimeError("quota")
        return png()


def edition():
    news = {"url": "https://news/photo.jpg", "credit": "BBC", "article_url": "x", "kind": "news"}
    return {"date": "2026-12-06", "edition_id": "2026-12-06-0531", "topics": [
        {"id": "world", "stories": [
            {"id": "world-1", "photo_query": "harbor at dawn", "location": "Rotterdam", "image": news, "images": [news]},
            {"id": "world-2", "photo_query": "parliament building", "location": "Global", "image": news, "images": [news]},
        ]}]}


def test_illustrations_replace_photos_and_are_phone_sized(tmp_path):
    gen = FakeGenerator()
    e = illustrate.illustrate(edition(), tmp_path, gen)
    s1 = e["topics"][0]["stories"][0]
    assert s1["images"] == [{"url": "images/2026-12-06-0531/world-1.jpg", "credit": "AI illustration",
                             "article_url": "", "kind": "ai"}]
    assert s1["image"] == s1["images"][0] and e["topics"][0]["image"] == s1["image"]
    with Image.open(tmp_path / s1["images"][0]["url"]) as img:
        assert img.format == "JPEG" and img.width == illustrate.MAX_WIDTH
    assert "Subject: harbor at dawn. Setting: Rotterdam." in gen.prompts[0] or "Subject: harbor at dawn. Setting: Rotterdam." in gen.prompts[1]
    assert all("No real people" in p and "no text" in p.lower() for p in gen.prompts)
    assert not any("Setting: Global" in p for p in gen.prompts)


def test_failed_illustration_shows_the_card_not_a_news_photo(tmp_path):
    e = illustrate.illustrate(edition(), tmp_path, FakeGenerator(fail_for=("parliament",)))
    s2 = e["topics"][0]["stories"][1]
    assert s2["image"] is None and s2["images"] == []
    assert list(e["diagnostics"]["failed_illustrations"]) == ["world-2"]


def test_find_image_data_in_response_shapes():
    assert illustrate.find_image_data({"output_image": {"data": "AAA"}}) == "AAA"
    nested = {"steps": [{"type": "thought"}, {"type": "model_output", "content": [{"type": "text"}, {"type": "image", "data": "BBB"}]}]}
    assert illustrate.find_image_data(nested) == "BBB"
    assert illustrate.find_image_data({"steps": []}) is None


def test_aspect_ratio_falls_back_to_square(monkeypatch):
    calls = []

    class Resp:
        def __init__(self, status, body):
            self.status_code, self._body, self.text = status, body, json.dumps(body)

        def json(self):
            return self._body

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(self.status_code)

    def fake_post(url, headers, json, timeout):
        calls.append(json["response_format"]["aspect_ratio"])
        if json["response_format"]["aspect_ratio"] == "9:16":
            return Resp(400, {"error": {"message": "Unsupported aspect ratio 9:16"}})
        return Resp(200, {"output_image": {"data": base64.b64encode(b"img").decode()}})

    monkeypatch.setattr(illustrate.httpx, "post", fake_post)
    gen = illustrate.Gemini("k", "m", "9:16")
    assert gen.generate("p") == b"img" and calls == ["9:16", "1:1"]
    assert gen.generate("p") == b"img" and calls[-1] == "1:1"  # remembers the fallback


def test_no_key_means_no_change(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / "edition.json").write_text(json.dumps(edition()))
    monkeypatch.setattr(sys, "argv", ["illustrate.py", "--site", str(tmp_path)])
    assert illustrate.main() == 0
    assert json.loads((tmp_path / "edition.json").read_text()) == edition()


def entry(query, place="", uses=1, origin=None, url=None):
    story = {"photo_query": query, "location": place or "Global"}
    return {"tokens": illustrate.theme_tokens(query), "place": illustrate.place_of(story),
            "key": illustrate.picture_key(story), "query": query, "location": place or "Global",
            "origin": origin or f"images/{query}.jpg",
            "url": url or f"https://site/{query}.jpg", "uses": uses}


def test_same_theme_reuses_picture_and_remembers_origin(tmp_path):
    gen = FakeGenerator()
    library = [entry("harbor at dawn", "Rotterdam", origin="images/old/harbor.jpg", url="https://site/img.jpg")]
    fetched = []
    e = illustrate.illustrate(edition(), tmp_path, gen, library, fetch=lambda u: fetched.append(u) or b"jpegbytes")
    assert fetched == ["https://site/img.jpg"]
    assert len(gen.prompts) == 1 and "parliament building" in gen.prompts[0]
    assert e["diagnostics"]["reused_illustrations"] == 1
    first = e["topics"][0]["stories"][0]["image"]
    assert (tmp_path / first["url"]).read_bytes() == b"jpegbytes"
    assert first["origin"] == "images/old/harbor.jpg" and first["kind"] == "ai"


def test_theme_matching_rules():
    story = lambda q, place="Global": {"photo_query": q, "location": place}
    lib = [entry("stock exchange trading screen"), entry("oil tanker at sea"), entry("harbor crane", "Rotterdam")]
    find = lambda q, place="Global", taken=(), library=lib: illustrate.find_reusable(story(q, place), library, set(taken))
    assert find("stock market trading screens")["origin"] == "images/stock exchange trading screen.jpg"
    assert find("oil rig at sea") is None                      # different object
    assert find("tanker") is None                              # too little in common
    assert find("harbor crane", "Antwerp") is None             # other place
    assert find("harbor crane", "Rotterdam")["place"] == "rotterdam"
    assert find("stock exchange trading screen", taken=["images/stock exchange trading screen.jpg"]) is None


def test_worn_out_pictures_are_retired_but_exact_repeats_keep_theirs():
    story = {"photo_query": "oil tanker at sea", "location": "Global"}
    worn = [entry("oil tanker at sea", uses=illustrate.MAX_USES)]
    assert illustrate.find_reusable({"photo_query": "oil tanker on sea", "location": "Global"}, worn, set()) is None
    assert illustrate.find_reusable(story, worn, set()) is worn[0]


def test_picture_library_reads_live_and_archived_editions():
    def ed(edition_id, image_url, origin=None):
        image = {"url": image_url, "kind": "ai", **({"origin": origin} if origin else {})}
        return {"edition_id": edition_id, "topics": [{"stories": [
            {"id": "s", "photo_query": "oil tanker at sea", "location": "Global", "image": image}]}]}
    pages = {
        "https://b/intl/en/edition.json": ed("e3", "images/e3.jpg", "images/e1.jpg"),
        "https://b/intl/en/editions/index.json": {"editions": ["e3", "e2", "e1"]},
        "https://b/intl/en/editions/e2.json": ed("e2", "images/e2.jpg", "images/e1.jpg"),
        "https://b/intl/en/editions/e1.json": ed("e1", "images/e1.jpg"),
    }

    class Resp:
        def __init__(self, data): self.data, self.status_code = data, 200 if data is not None else 404
        def json(self): return self.data

    lib = illustrate.picture_library("https://b", ["intl/en"], get=lambda url, **kw: Resp(pages.get(url)))
    assert len(lib) == 1 and lib[0]["origin"] == "images/e1.jpg" and lib[0]["uses"] == 3
    assert illustrate.picture_library(None, ["intl/en"]) == []


def test_writer_gets_reusable_themes_least_used_first():
    lib = [entry("oil tanker at sea", uses=3), entry("computer chip close up", uses=1),
           entry("harbor crane", "Rotterdam", uses=2), entry("worn out picture", uses=illustrate.MAX_USES)]
    themes = illustrate.reusable_themes(lib)
    assert themes == ["computer chip close up", "harbor crane (location: Rotterdam)", "oil tanker at sea"]
