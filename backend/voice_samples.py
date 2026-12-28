"""Makes Dutch voice samples from today's edition, to compare voices by ear.

    python voice_samples.py --out ../samples
"""
import argparse
import base64
import os
from pathlib import Path

import httpx

import tts

LIVE = "https://jamiejilisen-jpg.github.io/daily-brief/nl/nl/edition.json"
STYLE = ("A calm, clear Dutch newsreader on public radio. Neutral and trustworthy, steady pace, "
         "natural emphasis, smooth flow between sentences.")


def gemini(model: str, voice: str, text: str) -> tuple[bytes, int]:
    body = {
        "model": model,
        "input": [{"type": "user_input", "content": [
            {"type": "text", "text": text,
             "annotations": [{"type": "speech_metadata", "style": STYLE}]}]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]},
    }
    resp = httpx.post("https://generativelanguage.googleapis.com/v1beta/interactions",
                      headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, json=body, timeout=180)
    if resp.status_code != 200:
        raise RuntimeError(f"{resp.status_code}: {resp.text[:400]}")
    audio = [c for s in resp.json().get("steps", []) if s.get("type") == "model_output"
             for c in s.get("content", []) if c.get("type") == "audio"]
    return tts.read_wav(base64.b64decode(audio[-1]["data"]))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="../samples")
    out = Path(parser.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)

    edition = httpx.get(LIVE, timeout=30, follow_redirects=True).json()
    stories = [t["stories"][0] for t in edition["topics"] if t.get("stories")][:2]
    # The first three sentences of the lead story of two sections.
    texts = [s["narration"][:tts.sentence_spans(s["narration"])[:3][-1][1]] for s in stories]
    (out / "text.txt").write_text("\n\n".join(texts), encoding="utf-8")

    google = tts.Google(api_key=os.environ["GOOGLE_TTS_API_KEY"])
    chirp = ("nl-NL-Chirp3-HD-Kore", "nl-NL-Chirp3-HD-Charon")
    variants = {
        "A-nu": lambda i: None,
        "B-chirp-in-een-keer": lambda i: google.synthesize_pcm(texts[i], chirp[i]),
        "C-gemini-flash": lambda i: gemini("gemini-3.8-flash-tts", ("Kore", "Charon")[i], texts[i]),
        "D-gemini-flash-lite": lambda i: gemini("gemini-3.8-flash-lite-tts", ("Kore", "Charon")[i], texts[i]),
        "E-gemini-andere-stemmen": lambda i: gemini("gemini-3.8-flash-tts", ("Sulafat", "Iapetus")[i], texts[i]),
    }
    for name, make in variants.items():
        try:
            parts, rate = [], None
            for i in range(len(texts)):
                if name == "A-nu":  # exactly how the app records today: sentence by sentence
                    mp3 = tts.render_by_sentence(google, texts[i], chirp[i])[0]
                    (out / f"{name}-{i + 1}.mp3").write_bytes(mp3)
                    continue
                pcm, rate = make(i)
                parts.append(tts.trim_silence(pcm, rate))
            if parts:
                gap = b"\x00\x00" * int(0.6 * rate)
                (out / f"{name}.mp3").write_bytes(tts.encode_mp3(gap.join(parts), rate))
            print("ok", name)
        except Exception as exc:
            print("FAILED", name, exc)


if __name__ == "__main__":
    main()
