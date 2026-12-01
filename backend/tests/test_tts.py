"""Offline tests for tts.py with a fake voice service."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tts  # noqa: E402


class FakeProvider:
    def __init__(self, fail_on=()):
        self.calls = []
        self.fail_on = fail_on

    def synthesize(self, text, voice):
        self.calls.append((text, voice))
        if text in self.fail_on:
            raise RuntimeError("boom")
        return b"MP3" + text.encode()


def edition():
    return {
        "date": "2026-12-01",
        "topics": [
            {"id": "markets", "intro_narration": "Intro M.", "stories": [
                {"id": "markets-1", "narration": "Story M1."}, {"id": "markets-2", "narration": "Story M2."}]},
            {"id": "world", "intro_narration": "Intro W.", "stories": [
                {"id": "world-1", "narration": "Story W1."}, {"id": "world-2"}]},  # no script: skipped
        ],
    }


def test_presenters_alternate_in_feed_order_and_files_are_written(tmp_path):
    fake = FakeProvider()
    e = tts.add_audio(edition(), tmp_path, fake, ("voiceA", "voiceB"))
    order = [(t, v) for t, v in fake.calls]
    assert sorted(order) == sorted([
        ("Intro M.", "voiceA"), ("Story M1.", "voiceB"), ("Story M2.", "voiceA"),
        ("Intro W.", "voiceB"), ("Story W1.", "voiceA"), (tts.OUTRO, "voiceB"),
    ])
    m = e["topics"][0]
    assert m["intro_audio"] == {"url": "audio/2026-12-01/intro-markets.mp3", "presenter": "A"}
    assert m["stories"][0]["audio"]["presenter"] == "B"
    assert "audio" not in e["topics"][1]["stories"][1]
    assert e["outro_audio"]["url"] == "audio/2026-12-01/outro.mp3"
    assert (tmp_path / "audio/2026-12-01/markets-1.mp3").read_bytes() == b"MP3Story M1."
    assert e["diagnostics"]["failed_audio"] == {}


def test_failed_clip_is_skipped_and_reported(tmp_path):
    e = tts.add_audio(edition(), tmp_path, FakeProvider(fail_on={"Story M2."}), ("a", "b"))
    assert "audio" not in e["topics"][0]["stories"][1]
    assert list(e["diagnostics"]["failed_audio"]) == ["markets-2"]
    assert e["topics"][0]["stories"][0]["audio"]["presenter"] == "B"  # others unaffected


def test_provider_config(monkeypatch):
    for var in ("TTS_PROVIDER", "TTS_VOICE_A", "TTS_VOICE_B", "ELEVENLABS_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    assert tts.make_provider() == (None, None)
    monkeypatch.setenv("TTS_PROVIDER", "elevenlabs")
    with pytest.raises(SystemExit):
        tts.make_provider()  # missing key and voices
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setenv("TTS_VOICE_A", "va")
    monkeypatch.setenv("TTS_VOICE_B", "vb")
    provider, voices = tts.make_provider()
    assert isinstance(provider, tts.ElevenLabs) and voices == ("va", "vb")


def test_cli_without_provider_leaves_edition_untouched(tmp_path, monkeypatch):
    monkeypatch.delenv("TTS_PROVIDER", raising=False)
    (tmp_path / "edition.json").write_text(json.dumps(edition()))
    monkeypatch.setattr(sys, "argv", ["tts.py", "--site", str(tmp_path)])
    assert tts.main() == 0
    assert json.loads((tmp_path / "edition.json").read_text()) == edition()


def test_google_with_api_key(monkeypatch):
    for var in ("TTS_VOICE_A", "TTS_VOICE_B", "GOOGLE_TTS_CREDENTIALS"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("TTS_PROVIDER", "google")
    monkeypatch.delenv("GOOGLE_TTS_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        tts.make_provider()
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "abc")
    provider, voices = tts.make_provider()
    assert provider.headers == {"x-goog-api-key": "abc"}
    assert voices == tts.GOOGLE_DEFAULT_VOICES
