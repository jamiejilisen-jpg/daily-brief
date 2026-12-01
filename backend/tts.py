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
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

OUTRO = "That's your Daily Brief for today. Check the sources on each story for the full reporting."

GOOGLE_DEFAULT_VOICES = ("en-US-Chirp3-HD-Kore", "en-US-Chirp3-HD-Charon")  # female, male


class ElevenLabs:
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def synthesize(self, text: str, voice: str) -> bytes:
        resp = httpx.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            params={"output_format": "mp3_44100_64"},
            headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
            json={"text": text, "model_id": self.model},
            timeout=120,
        )
        resp.raise_for_status()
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

    def synthesize(self, text: str, voice: str) -> bytes:
        import base64

        language = "-".join(voice.split("-")[:2])  # "en-US-Chirp3-HD-Kore" -> "en-US"
        resp = httpx.post(
            "https://texttospeech.googleapis.com/v1/text:synthesize",
            headers=self.headers,
            json={
                "input": {"text": text},
                "voice": {"languageCode": language, "name": voice},
                "audioConfig": {"audioEncoding": "MP3"},
            },
            timeout=120,
        )
        resp.raise_for_status()
        return base64.b64decode(resp.json()["audioContent"])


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
    folder = Path("audio") / edition["date"]
    (site / folder).mkdir(parents=True, exist_ok=True)
    clips = clips_in_feed_order(edition)

    def render(job):
        index, (clip_id, target, field, text) = job
        presenter = "A" if index % 2 == 0 else "B"
        try:
            audio = provider.synthesize(text, voices[0] if presenter == "A" else voices[1])
        except Exception as exc:
            return clip_id, None, f"{type(exc).__name__}: {exc}"[:200]
        rel = (folder / f"{clip_id}.mp3").as_posix()
        (site / rel).write_bytes(audio)
        target[field] = {"url": rel, "presenter": presenter}
        return clip_id, len(audio), None

    failed = {}
    total = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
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
    parser.add_argument("--site", default="../site", help="folder holding edition.json (default ../site)")
    args = parser.parse_args()
    provider, voices = make_provider()
    if provider is None:
        print("TTS_PROVIDER not set: skipping audio (the app uses the iPhone voice).")
        return 0
    site = Path(args.site)
    path = site / "edition.json"
    edition = json.loads(path.read_text(encoding="utf-8"))
    add_audio(edition, site, provider, voices)
    path.write_text(json.dumps(edition, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
