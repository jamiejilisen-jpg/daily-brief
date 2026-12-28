"""Generate natural voice-over MP3s for an edition, with two alternating presenters.

    python tts.py --site ../site      # reads and updates site/edition.json, writes site/audio/...

Configuration (environment variables; in GitHub: Settings -> Secrets and variables -> Actions):
    TTS_PROVIDER         "elevenlabs" or "google". Empty or unset: no audio is made and the
                         app uses the iPhone's built-in voice, as before.
    TTS_VOICE_A          presenter A (ElevenLabs voice ID, or Google voice name)
    TTS_VOICE_B          presenter B
    ELEVENLABS_API_KEY   secret, for TTS_PROVIDER=elevenlabs
    ELEVENLABS_MODEL     optional, default eleven_multilingual_v2
    GOOGLE_TTS_API_KEY   secret: a Google Cloud API key restricted to the Text-to-Speech
                         API, for TTS_PROVIDER=google
    GOOGLE_TTS_CREDENTIALS  alternative secret: the full JSON of a service-account key

Presenters alternate in feed order: topic intro, stories, next topic, ..., outro.
A clip that fails is skipped; the app reads that item with the iPhone voice instead.

Google clips are recorded one sentence at a time. Generative voices drift on long
inputs (odd pauses, repeated words); short inputs are far more reliable. Sentences are
trimmed, joined with an even pause, and their exact start/end times are saved so the
app's captions follow the voice. A sentence that comes out much longer than expected
(a sign of a stutter or long pause) is recorded again, keeping the best take.
"""

from __future__ import annotations

import argparse
import array
import base64
import io
import json
import os
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

OUTRO = "That's your Daily Brief for today. Check the sources on each story for the full reporting."

GOOGLE_DEFAULT_VOICES = ("en-US-Chirp3-HD-Kore", "en-US-Chirp3-HD-Charon")  # female, male
LOCALES = {"en": "en-US", "nl": "nl-NL"}


def voices_for_language(provider, voices: tuple[str, str], language: str) -> tuple[str, str]:
    """The presenters' voices for an edition's language. Google voice names start with a
    locale ("en-US-Chirp3-HD-Kore"), so the same presenter in Dutch is "nl-NL-Chirp3-HD-Kore".
    TTS_VOICE_A_NL / TTS_VOICE_B_NL (etc.) override this. ElevenLabs voices are multilingual."""
    suffix = language.upper()
    override = (os.environ.get(f"TTS_VOICE_A_{suffix}", "").strip(), os.environ.get(f"TTS_VOICE_B_{suffix}", "").strip())
    if all(override):
        return override
    if isinstance(provider, Google) and language in LOCALES:
        def localize(name: str) -> str:
            parts = name.split("-")
            return "-".join([*LOCALES[language].split("-"), *parts[2:]]) if len(parts) > 2 else name
        return localize(voices[0]), localize(voices[1])
    return voices

SENTENCE_GAP_SECONDS = 0.32  # pause inserted between sentences
SILENCE_THRESHOLD = 400  # 16-bit amplitude treated as silence when trimming
WORDS_PER_SECOND = 2.6  # typical news-reading pace, for spotting bad takes
MAX_TAKES = 3

# Dutch: Gemini TTS reads a whole story in one go, with a newsreader style.
GEMINI_MODEL = "gemini-3.8-flash-lite-tts"
GEMINI_VOICES = ("Kore", "Charon")  # female, male
GEMINI_STYLE = ("A calm, clear Dutch newsreader on public radio. Neutral and trustworthy, steady pace, "
                "natural emphasis, smooth flow between sentences.")
GEMINI_GIVE_UP_AFTER = 3  # failures in a row, then the rest of the run uses the fallback voice


# ---------- Providers ----------

def _post_with_retry(url: str, attempts: int = 7, **kwargs) -> httpx.Response:
    """POST, retrying rate limits and server errors with growing waits (2, 4, 8 … 60 s),
    or as long as the service asks (Retry-After)."""
    for attempt in range(attempts):
        resp = httpx.post(url, timeout=120, **kwargs)
        if resp.status_code == 429 or resp.status_code >= 500:
            retry_after = resp.headers.get("retry-after", "")
            wait = float(retry_after) if retry_after.replace(".", "", 1).isdigit() else min(60, 2 ** (attempt + 1))
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp
    resp.raise_for_status()
    return resp


class ElevenLabs:
    """Records each item in one request (MP3); captions fall back to an estimate."""

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def synthesize(self, text: str, voice: str) -> bytes:
        resp = _post_with_retry(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            params={"output_format": "mp3_44100_64"},
            headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
            json={"text": text, "model_id": self.model},
        )
        return resp.content


class Google:
    """Google Cloud Text-to-Speech (Chirp 3 HD voices).

    Authenticates with an API key (simplest; new Google accounts block service-account
    key files by default) or with a service-account JSON key."""

    def __init__(self, api_key: str = "", credentials_json: str = ""):
        if api_key:
            self.headers = {"x-goog-api-key": api_key}
            return
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account

        info = json.loads(credentials_json)
        creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        creds.refresh(Request())
        self.headers = {"Authorization": f"Bearer {creds.token}"}

    def synthesize_pcm(self, text: str, voice: str) -> tuple[bytes, int]:
        """Returns (16-bit mono PCM, sample rate) for one sentence."""
        language = "-".join(voice.split("-")[:2])  # "en-US-Chirp3-HD-Kore" -> "en-US"
        resp = _post_with_retry(
            "https://texttospeech.googleapis.com/v1/text:synthesize",
            headers=self.headers,
            json={
                "input": {"text": text},
                "voice": {"languageCode": language, "name": voice},
                "audioConfig": {"audioEncoding": "LINEAR16"},
            },
        )
        return read_wav(base64.b64decode(resp.json()["audioContent"]))


class Gemini:
    """Gemini TTS (Dutch). Records a whole story in one request, which sounds more natural than
    sentence by sentence. If it fails, the `fallback` voice (Google Chirp) records the clip."""

    def __init__(self, api_key: str, model: str = GEMINI_MODEL, voices=GEMINI_VOICES,
                 fallback=None, fallback_voices=None):
        self.api_key, self.model, self.voices = api_key, model, voices
        self.fallback, self.fallback_voices = fallback, fallback_voices
        self.failures = 0

    def synthesize_whole(self, text: str, voice: str) -> tuple[bytes, int]:
        """Returns (16-bit mono PCM, sample rate) for a whole text."""
        body = {
            "model": self.model,
            "input": [{"type": "user_input", "content": [
                {"type": "text", "text": text,
                 "annotations": [{"type": "speech_metadata", "style": GEMINI_STYLE}]}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]},
        }
        resp = _post_with_retry("https://generativelanguage.googleapis.com/v1beta/interactions",
                                attempts=4, headers={"x-goog-api-key": self.api_key}, json=body)
        audio = [c for step in resp.json().get("steps", []) if step.get("type") == "model_output"
                 for c in step.get("content", []) if c.get("type") == "audio"]
        if not audio:
            raise ValueError("no audio in the answer")
        return read_wav(base64.b64decode(audio[-1]["data"]))


def make_provider():
    name = os.environ.get("TTS_PROVIDER", "").strip().lower()
    if not name:
        return None, None
    voice_a = os.environ.get("TTS_VOICE_A", "").strip()
    voice_b = os.environ.get("TTS_VOICE_B", "").strip()
    if name == "elevenlabs":
        key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
        if not key or not voice_a or not voice_b:
            raise SystemExit("ElevenLabs needs ELEVENLABS_API_KEY, TTS_VOICE_A and TTS_VOICE_B.")
        model = os.environ.get("ELEVENLABS_MODEL", "").strip() or "eleven_multilingual_v2"
        return ElevenLabs(key, model), (voice_a, voice_b)
    if name == "google":
        api_key = os.environ.get("GOOGLE_TTS_API_KEY", "").strip()
        creds = os.environ.get("GOOGLE_TTS_CREDENTIALS", "").strip()
        if not api_key and not creds:
            raise SystemExit("Google needs GOOGLE_TTS_API_KEY (or GOOGLE_TTS_CREDENTIALS, a service-account JSON).")
        provider = Google(api_key=api_key, credentials_json=creds)
        return provider, (voice_a or GOOGLE_DEFAULT_VOICES[0], voice_b or GOOGLE_DEFAULT_VOICES[1])
    raise SystemExit(f"Unknown TTS_PROVIDER {name!r}; use 'elevenlabs' or 'google'.")


# ---------- Audio helpers ----------

def read_wav(data: bytes) -> tuple[bytes, int]:
    with wave.open(io.BytesIO(data)) as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            raise ValueError("expected 16-bit mono audio")
        return w.readframes(w.getnframes()), w.getframerate()


def trim_silence(pcm: bytes, sample_rate: int, keep_seconds: float = 0.04) -> bytes:
    """Cut leading/trailing silence so the pauses between sentences are even."""
    samples = array.array("h")
    samples.frombytes(pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    start = next((i for i, s in enumerate(samples) if abs(s) > SILENCE_THRESHOLD), None)
    if start is None:
        return b""
    end = next(i for i in range(len(samples) - 1, -1, -1) if abs(samples[i]) > SILENCE_THRESHOLD)
    pad = int(keep_seconds * sample_rate)
    return pcm[max(0, start - pad) * 2:min(len(samples), end + 1 + pad) * 2]


def encode_mp3(pcm: bytes, sample_rate: int) -> bytes:
    import lameenc

    encoder = lameenc.Encoder()
    encoder.set_bit_rate(64)
    encoder.set_in_sample_rate(sample_rate)
    encoder.set_channels(1)
    encoder.set_quality(2)
    return bytes(encoder.encode(pcm) + encoder.flush())


# ---------- Text helpers ----------

_CLOSERS = set("\"')”’")
_OPENERS = set("\"“")


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Same rule as the app's caption splitter: split after . ! ? (plus closing quotes)
    when the next word starts with a capital letter, digit or opening quote."""
    spans, start, i, n = [], 0, 0, len(text)
    while i < n:
        nxt = i + 1
        if text[i] in ".!?":
            while nxt < n and text[nxt] in _CLOSERS:
                nxt += 1
            look = nxt
            while look < n and text[look].isspace():
                look += 1
            if look > nxt and look < n and (text[look].isupper() or text[look].isdigit() or text[look] in _OPENERS):
                spans.append((start, nxt))
                start = nxt = look
        i = nxt
    if start < n:
        spans.append((start, n))
    return [(a, b) for a, b in spans if text[a:b].strip()]


def utf16_offset(text: str, index: int) -> int:
    """The app measures text in UTF-16 units (NSString), Python in code points."""
    return len(text[:index].encode("utf-16-le")) // 2


def render_by_sentence(provider, text: str, voice: str) -> tuple[bytes, list[dict], float]:
    """Record sentence by sentence; returns (mp3, segments, duration in seconds)."""
    pcm_parts: list[bytes] = []
    segments: list[dict] = []
    sample_rate = None
    cursor = 0.0
    for a, b in sentence_spans(text):
        sentence = text[a:b].strip()
        expected = len(sentence.split()) / WORDS_PER_SECOND
        best = None
        for _ in range(MAX_TAKES):
            pcm, rate = provider.synthesize_pcm(sentence, voice)
            pcm = trim_silence(pcm, rate)
            seconds = len(pcm) / 2 / rate
            if best is None or seconds < best[2]:
                best = (pcm, rate, seconds)
            # A take far longer than the words need usually holds a stutter or long pause.
            if seconds <= expected * 1.5 + 0.8:
                break
        pcm, rate, seconds = best
        if sample_rate is None:
            sample_rate = rate
        elif rate != sample_rate:
            raise ValueError("sample rate changed between sentences")
        if pcm_parts:
            gap = b"\x00\x00" * int(SENTENCE_GAP_SECONDS * rate)
            pcm_parts.append(gap)
            cursor += len(gap) / 2 / rate
        segments.append({
            "start": round(cursor, 3),
            "end": round(cursor + seconds, 3),
            "text_start": utf16_offset(text, a),
            "text_end": utf16_offset(text, b),
        })
        pcm_parts.append(pcm)
        cursor += seconds
    if sample_rate is None:
        raise ValueError("no speakable text")
    return encode_mp3(b"".join(pcm_parts), sample_rate), segments, round(cursor, 3)


def find_pauses(pcm: bytes, sample_rate: int, min_seconds: float = 0.18) -> list[tuple[float, float]]:
    """(start, end) in seconds of the silences inside a recording."""
    samples = array.array("h")
    samples.frombytes(pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    window = max(1, int(sample_rate * 0.02))
    pauses, start = [], None
    for i in range(0, len(samples), window):
        chunk = samples[i:i + window]
        quiet = max(max(chunk), -min(chunk)) <= SILENCE_THRESHOLD
        if quiet and start is None:
            start = i
        elif not quiet and start is not None:
            if (i - start) / sample_rate >= min_seconds:
                pauses.append((start / sample_rate, i / sample_rate))
            start = None
    return pauses


def align_sentences(text: str, pcm: bytes, sample_rate: int) -> tuple[list[dict], float]:
    """Caption timings for a recording of the whole text: each sentence boundary is expected
    in proportion to the characters before it, and snapped to the nearest pause."""
    spans = sentence_spans(text)
    duration = len(pcm) / 2 / sample_rate
    total = sum(b - a for a, b in spans)
    pauses = find_pauses(pcm, sample_rate)
    segments, start, spoken = [], 0.0, 0
    for n, (a, b) in enumerate(spans):
        spoken += b - a
        if n == len(spans) - 1:
            end, next_start = duration, duration
        else:
            expected = duration * spoken / total
            near = [p for p in pauses if p[0] > start and abs((p[0] + p[1]) / 2 - expected) <= 2.0]
            if near:
                end, next_start = min(near, key=lambda p: abs((p[0] + p[1]) / 2 - expected))
            else:
                end = next_start = max(start, expected)
        segments.append({"start": round(start, 3), "end": round(end, 3),
                         "text_start": utf16_offset(text, a), "text_end": utf16_offset(text, b)})
        start = next_start
    return segments, round(duration, 3)


def render_whole(provider, text: str, voice: str) -> tuple[bytes, list[dict], float]:
    """Record the whole text in one go; returns (mp3, segments, duration in seconds)."""
    if not sentence_spans(text):
        raise ValueError("no speakable text")
    expected = len(text.split()) / WORDS_PER_SECOND
    best = None
    for _ in range(MAX_TAKES):
        pcm, rate = provider.synthesize_whole(text, voice)
        pcm = trim_silence(pcm, rate)
        ratio = len(pcm) / 2 / rate / expected
        # Far too long means a stutter or a repeat; far too short means words were skipped.
        score = abs(ratio - 1)
        if pcm and (best is None or score < best[0]):
            best = (score, pcm, rate)
        if 0.65 <= ratio <= 1.5:
            break
    if best is None:
        raise ValueError("silent recording")
    _, pcm, rate = best
    segments, duration = align_sentences(text, pcm, rate)
    return encode_mp3(pcm, rate), segments, duration


# ---------- Edition ----------

def clips_in_feed_order(edition: dict) -> list[tuple[str, dict, str, str]]:
    """(clip id, object to attach audio to, field name, text) in the order the app plays them."""
    clips = []
    for topic in edition["topics"]:
        if topic.get("intro_narration"):
            clips.append((f"intro-{topic['id']}", topic, "intro_audio", topic["intro_narration"]))
        for story in topic["stories"]:
            if story.get("narration"):
                clips.append((story["id"], story, "audio", story["narration"]))
    edition.setdefault("outro_narration", OUTRO)
    clips.append(("outro", edition, "outro_audio", edition["outro_narration"]))
    return clips


def add_audio(edition: dict, site: Path, provider, voices: tuple[str, str]) -> dict:
    # Each edition gets its own folder, so a phone never mixes up morning and evening audio.
    edition_id = edition.get("edition_id", edition["date"])
    # One folder per channel (region-language) and edition.
    folder = Path("audio") / edition["channel"] / edition_id if edition.get("channel") else Path("audio") / edition_id
    (site / folder).mkdir(parents=True, exist_ok=True)
    clips = clips_in_feed_order(edition)

    def render(job):
        index, (clip_id, target, field, text) = job
        presenter = "A" if index % 2 == 0 else "B"
        voice = voices[0] if presenter == "A" else voices[1]
        clip: dict = {"presenter": presenter}
        try:
            if isinstance(provider, Gemini):
                audio = None
                if provider.failures < GEMINI_GIVE_UP_AFTER:
                    try:
                        gemini_voice = provider.voices[0 if presenter == "A" else 1]
                        audio, segments, duration = render_whole(provider, text, gemini_voice)
                        provider.failures = 0
                    except Exception as exc:
                        provider.failures += 1
                        print(f"  ! {clip_id}: Gemini voice failed: {exc}"[:200], file=sys.stderr)
                        if not provider.fallback:
                            raise
                if audio is None:
                    if not provider.fallback:
                        raise ValueError("Gemini voice unavailable")
                    other = provider.fallback_voices[0 if presenter == "A" else 1]
                    audio, segments, duration = render_by_sentence(provider.fallback, text, other)
                clip.update(segments=segments, duration=duration)
            elif hasattr(provider, "synthesize_pcm"):
                audio, segments, duration = render_by_sentence(provider, text, voice)
                clip.update(segments=segments, duration=duration)
            else:
                audio = provider.synthesize(text, voice)
        except Exception as exc:
            return clip_id, None, f"{type(exc).__name__}: {exc}"[:200]
        rel = (folder / f"{clip_id}.mp3").as_posix()
        (site / rel).write_bytes(audio)
        target[field] = {"url": rel, **clip}
        return clip_id, len(audio), None

    failed = {}
    total = 0
    # Google limits requests per minute and records sentence by sentence, so fewer at once.
    workers = 2 if hasattr(provider, "synthesize_pcm") or isinstance(provider, Gemini) else 4
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for clip_id, size, error in pool.map(render, enumerate(clips)):
            if error:
                failed[clip_id] = error
                print(f"  ! {clip_id}: {error}", file=sys.stderr)
            else:
                total += size
    edition.setdefault("diagnostics", {})["failed_audio"] = failed
    print(f"Audio: {len(clips) - len(failed)}/{len(clips)} clips, {total / 1e6:.1f} MB")
    return edition


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", default="../site", help="the website folder (default ../site)")
    parser.add_argument("--channel", default="", help="e.g. intl/en; empty means the site root edition")
    args = parser.parse_args()
    provider, voices = make_provider()
    if provider is None:
        print("TTS_PROVIDER not set: skipping audio (the app uses the iPhone voice).")
        return 0
    site = Path(args.site)
    folder = site / args.channel if args.channel else site
    path = folder / "edition.json"
    if not path.exists():
        print(f"No edition at {path}; skipping.")
        return 0
    edition = json.loads(path.read_text(encoding="utf-8"))
    voices = voices_for_language(provider, voices, edition.get("language", "en"))
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if edition.get("language") == "nl" and key and os.environ.get("TTS_PROVIDER_NL", "").strip() != "google":
        provider = Gemini(key, fallback=provider, fallback_voices=voices)
        voices = provider.voices
    print(f"Voices for {args.channel or 'root'}: {voices[0]}, {voices[1]}")
    add_audio(edition, site, provider, voices)
    payload = json.dumps(edition, ensure_ascii=False, indent=2)
    path.write_text(payload, encoding="utf-8")
    # The archived copy gets the audio too, so the app can play older editions.
    archived = folder / "editions" / f"{edition.get('edition_id', edition['date'])}.json"
    if archived.parent.is_dir():
        archived.write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
