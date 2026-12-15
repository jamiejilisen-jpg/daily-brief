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


def test_repeated_story_reuses_earlier_picture(tmp_path):
    gen = FakeGenerator()
    reuse = {illustrate.picture_key({"photo_query": "Harbor at dawn", "location": "Rotterdam"}): "https://site/img.jpg"}
    fetched = []
    e = illustrate.illustrate(edition(), tmp_path, gen, reuse, fetch=lambda u: fetched.append(u) or b"jpegbytes")
    assert fetched == ["https://site/img.jpg"]
    assert len(gen.prompts) == 1 and "parliament building" in gen.prompts[0]
    assert e["diagnostics"]["reused_illustrations"] == 1
    assert (tmp_path / e["topics"][0]["stories"][0]["image"]["url"]).read_bytes() == b"jpegbytes"
