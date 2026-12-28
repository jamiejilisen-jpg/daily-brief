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
        "edition_id": "2026-12-01-0531",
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
    assert m["intro_audio"] == {"url": "audio/2026-12-01-0531/intro-markets.mp3", "presenter": "A"}
    assert m["stories"][0]["audio"]["presenter"] == "B"
    assert "audio" not in e["topics"][1]["stories"][1]
    assert e["outro_audio"]["url"] == "audio/2026-12-01-0531/outro.mp3"
    assert (tmp_path / "audio/2026-12-01-0531/markets-1.mp3").read_bytes() == b"MP3Story M1."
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


# ---------- sentence-by-sentence recording ----------

import io as _io
import math as _math
import struct as _struct
import wave as _wave

RATE = 24000


def _wav(seconds_speech, lead=0.3, tail=0.3, rate=RATE):
    """A WAV with silence, a tone (stand-in for speech), and silence."""
    frames = [0] * int(lead * rate)
    frames += [int(6000 * _math.sin(2 * _math.pi * 220 * i / rate)) for i in range(int(seconds_speech * rate))]
    frames += [0] * int(tail * rate)
    buf = _io.BytesIO()
    with _wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(_struct.pack(f"<{len(frames)}h", *frames))
    return buf.getvalue()


class FakePCM:
    """Speaks 0.4 s per word; can be told to stutter on the first take of a sentence."""

    def __init__(self, stutter_once=()):
        self.calls = []
        self.stutter_once = set(stutter_once)

    def synthesize_pcm(self, text, voice):
        self.calls.append(text)
        seconds = 0.4 * len(text.split())
        if text in self.stutter_once:
            self.stutter_once.discard(text)
            seconds *= 3  # a bad take: far too long
        return tts.read_wav(_wav(seconds))


def test_sentence_spans_match_app_rule():
    text = 'The U.S. said it acted. "We will respond," Iran said. Talks resume in 2027? Yes.'
    assert [text[a:b] for a, b in tts.sentence_spans(text)] == [
        "The U.S. said it acted.", '"We will respond," Iran said.', "Talks resume in 2027?", "Yes."]


def test_utf16_offsets_for_app():
    assert tts.utf16_offset("a\U0001F600b", 2) == 3  # emoji counts as 2 UTF-16 units


def test_render_by_sentence_trims_joins_and_times_segments():
    text = "Oil rose three percent. The operator said repairs take a week."
    mp3, segments, duration = tts.render_by_sentence(FakePCM(), text, "v")
    assert mp3[:3] == b"ID3" or mp3[0] == 0xFF  # an MP3 stream
    assert len(segments) == 2
    first, second = segments
    # leading/trailing 0.3 s silence trimmed (40 ms kept each side)
    assert abs((first["end"] - first["start"]) - (1.6 + 0.08)) < 0.02
    assert abs(second["start"] - first["end"] - tts.SENTENCE_GAP_SECONDS) < 0.002
    assert first["start"] == 0 and abs(duration - second["end"]) < 0.002
    assert text[first["text_start"]:first["text_end"]] == "Oil rose three percent."
    assert text[second["text_start"]:second["text_end"]].startswith("The operator")


def test_bad_take_is_recorded_again():
    text = "One two three four. Five six."
    fake = FakePCM(stutter_once={"One two three four."})
    _, segments, _ = tts.render_by_sentence(fake, text, "v")
    assert fake.calls.count("One two three four.") == 2
    assert segments[0]["end"] < 2.0  # the good take was kept


def test_add_audio_saves_segments_for_sentence_providers(tmp_path):
    e = tts.add_audio(edition(), tmp_path, FakePCM(), ("a", "b"))
    clip = e["topics"][0]["stories"][0]["audio"]
    assert clip["presenter"] == "B" and clip["segments"][0]["start"] == 0 and clip["duration"] > 0
    assert (tmp_path / clip["url"]).stat().st_size > 0


def test_rate_limit_is_retried_with_retry_after(monkeypatch):
    calls, sleeps = [], []

    class R:
        def __init__(self, status, headers=None):
            self.status_code, self.headers = status, headers or {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(self.status_code)

    responses = [R(429, {"retry-after": "3"}), R(429), R(200)]
    monkeypatch.setattr(tts.httpx, "post", lambda url, timeout, **kw: calls.append(url) or responses.pop(0))
    monkeypatch.setattr(tts.time, "sleep", sleeps.append)
    assert tts._post_with_retry("https://x").status_code == 200
    assert sleeps == [3.0, 4]


def _tone(seconds, rate=24000):
    return (b"\x00\x20" * int(seconds * rate))


def _quiet(seconds, rate=24000):
    return b"\x00\x00" * int(seconds * rate)


def test_whole_recording_captions_snap_to_pauses():
    text = "Dit is de eerste zin van het bericht. Daarna volgt de tweede zin."
    pcm = _tone(2.2) + _quiet(0.4) + _tone(1.6)
    segments, duration = tts.align_sentences(text, pcm, 24000)
    assert len(segments) == 2 and duration == 4.2
    assert abs(segments[0]["end"] - 2.2) < 0.05 and abs(segments[1]["start"] - 2.6) < 0.05
    assert segments[1]["end"] == 4.2 and segments[1]["text_start"] == text.index("Daarna")


def test_gemini_failure_falls_back_and_stops_trying(tmp_path):
    class Broken(tts.Gemini):
        calls = 0

        def synthesize_whole(self, text, voice):
            Broken.calls += 1
            raise RuntimeError("quota")

    class Chirp:
        def synthesize_pcm(self, sentence, voice):
            return _tone(1.0), 24000

    stories = [{"id": f"s{i}", "narration": "Een korte zin."} for i in range(8)]
    edition = {"date": "2026-12-28", "channel": "nl/nl", "topics": [{"id": "t", "stories": stories}]}
    provider = Broken("key", fallback=Chirp(), fallback_voices=("a", "b"))
    tts.add_audio(edition, tmp_path, provider, provider.voices)
    assert all(s["audio"]["segments"] for s in stories)
    assert Broken.calls <= tts.GEMINI_GIVE_UP_AFTER + 1
