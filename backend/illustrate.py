"""Give every story an AI illustration instead of a news photo.

    python illustrate.py --site ../site      # updates site/edition.json, writes site/images/...

Runs only when GEMINI_API_KEY is set (a key from Google AI Studio); otherwise the edition
keeps its photos. With the key set, a story whose illustration fails gets no photo at all
(the app shows its designed card), never a news-site photo. Illustrations replace photos from news websites, which avoids using
publishers' copyrighted images.

Rules for every image: an editorial illustration (clearly not a photo) of the story's
subject, with no text, no real or recognizable people, no flags and no political symbols,
so an image can never pass for a picture of the actual event or take a side. The app
labels them "AI illustration".

Settings (environment):
    GEMINI_API_KEY        secret; turns illustrations on
    ILLUSTRATION_MODEL    default gemini-3.1-flash-lite-image (cheapest current image model)
    ILLUSTRATION_ASPECT   default 9:16 (portrait); falls back to 1:1 if the model refuses it
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"
DEFAULT_MODEL = "gemini-3.1-flash-lite-image"
MAX_WIDTH = 1080

STYLE = (
    "Editorial illustration for a news app, in a modern flat vector style with soft gradients "
    "and subtle paper grain. Calm, serious mood. Limited palette of deep blues, teals and slate "
    "with one warm accent color. Clean simple shapes and generous empty space in the lower third "
    "of the image. It must look like an illustration, never like a photograph. "
    "Strictly no text, letters, numbers or logos. No real people, no recognizable faces, no "
    "identifiable public figures; any people are small, faceless silhouettes. No national flags, "
    "no party colors and no political or religious symbols. Do not depict violence or injury."
)


def prompt_for(story: dict) -> str:
    subject = story.get("photo_query") or story.get("key_figure_label") or "world news"
    place = story.get("location")
    where = f" Setting: {place}." if place and place.lower() != "global" else ""
    return f"{STYLE}\n\nSubject: {subject}.{where}"


def find_image_data(payload) -> str | None:
    """The base64 image in an Interactions API response (output_image.data, or nested)."""
    if isinstance(payload, dict):
        output = payload.get("output_image")
        if isinstance(output, dict) and output.get("data"):
            return output["data"]
        if payload.get("type") == "image" and isinstance(payload.get("data"), str):
            return payload["data"]
        for value in payload.values():
            found = find_image_data(value)
            if found:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = find_image_data(item)
            if found:
                return found
    return None


class Gemini:
    def __init__(self, api_key: str, model: str, aspect: str):
        self.api_key, self.model, self.aspect = api_key, model, aspect
        self.stopped: str | None = None  # set when retrying is pointless (no quota for this key)

    def generate(self, prompt: str) -> bytes:
        if self.stopped:
            raise RuntimeError(self.stopped)
        for attempt in range(6):
            resp = httpx.post(
                ENDPOINT,
                headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json",
                         "Api-Revision": API_REVISION},
                json={
                    "model": self.model,
                    "input": prompt,
                    "response_format": {"type": "image", "mime_type": "image/jpeg",
                                        "aspect_ratio": self.aspect, "image_size": "1K"},
                },
                timeout=180,
            )
            if resp.status_code == 400 and self.aspect != "1:1" and "aspect" in resp.text.lower():
                print(f"  Aspect ratio {self.aspect} not accepted; using 1:1.", file=sys.stderr)
                self.aspect = "1:1"
                continue
            if resp.status_code == 402:  # no credit left on the key's billing account
                self.stopped = f"Google image billing needs attention (402): {resp.text[:400]}"
                print(f"  ! {self.stopped}", file=sys.stderr)
                raise RuntimeError(self.stopped)
            if resp.status_code == 429:
                detail = resp.text[:600]
                lowered = detail.lower()
                # A quota of zero (no billing on the key's project) never recovers: stop at once.
                if "limit: 0" in lowered or "billing" in lowered or "free_tier" in lowered:
                    self.stopped = f"No image quota for this key (Google says: {detail})"
                    print(f"  ! {self.stopped}", file=sys.stderr)
                    raise RuntimeError(self.stopped)
                wait = resp.headers.get("retry-after")
                time.sleep(min(60, float(wait)) if wait and wait.replace(".", "").isdigit() else 10 * (attempt + 1))
                continue
            if resp.status_code >= 500:
                time.sleep(5 * (attempt + 1))
                continue
            resp.raise_for_status()
            data = find_image_data(resp.json())
            if not data:
                raise ValueError("no image in response")
            return base64.b64decode(data)
        print(f"  ! Gemini keeps answering {resp.status_code}: {resp.text[:600]}", file=sys.stderr)
        resp.raise_for_status()
        raise ValueError("image generation kept failing")


def to_jpeg(data: bytes) -> bytes:
    """Phone-sized JPEG, so illustrations load quickly."""
    from PIL import Image

    image = Image.open(io.BytesIO(data)).convert("RGB")
    if image.width > MAX_WIDTH:
        image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)), Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    return out.getvalue()


def picture_key(story: dict) -> str | None:
    q = (story.get("photo_query") or "").strip().lower()
    return f"{q}|{(story.get('location') or '').strip().lower()}" if q else None


def earlier_pictures(base_url: str | None, channel: str, date: str) -> dict[str, str]:
    """Illustrations in the live edition of this channel, if it is from the same day:
    picture key -> absolute image URL. A story repeated later in the day keeps its picture."""
    if not base_url:
        return {}
    url = f"{base_url}/{channel}/edition.json" if channel else f"{base_url}/edition.json"
    try:
        live = httpx.get(url, timeout=30, follow_redirects=True).json()
    except Exception:
        return {}
    if live.get("date") != date:
        return {}
    found = {}
    for topic in live.get("topics", []):
        for story in topic.get("stories", []):
            image = story.get("image") or {}
            key = picture_key(story)
            if key and image.get("kind") == "ai" and image.get("url"):
                found.setdefault(key, f"{base_url}/{image['url']}")
    return found


def download(url: str) -> bytes:
    response = httpx.get(url, timeout=60, follow_redirects=True)
    response.raise_for_status()
    return response.content


def illustrate(edition: dict, site: Path, generator, reuse: dict[str, str] | None = None,
               fetch=download) -> dict:
    edition_id = edition.get("edition_id", edition["date"])
    folder = Path("images") / edition["region"] / edition_id if edition.get("region") else Path("images") / edition_id
    (site / folder).mkdir(parents=True, exist_ok=True)
    stories = [s for t in edition["topics"] for s in t["stories"]]

    reuse = reuse or {}
    reused = []

    def render(story):
        jpeg = None
        earlier = reuse.get(picture_key(story) or "")
        if earlier:
            try:
                jpeg = fetch(earlier)
                reused.append(story["id"])
            except Exception:
                jpeg = None
        try:
            if jpeg is None:
                jpeg = to_jpeg(generator.generate(prompt_for(story)))
        except Exception as exc:
            # No news-site photos as a fallback: the app shows its designed card instead.
            story["images"] = []
            story["image"] = None
            return story["id"], f"{type(exc).__name__}: {exc}"[:200]
        rel = (folder / f"{story['id']}.jpg").as_posix()
        (site / rel).write_bytes(jpeg)
        illustration = {"url": rel, "credit": "AI illustration", "article_url": "", "kind": "ai"}
        story["images"] = [illustration]
        story["image"] = illustration
        return story["id"], None

    failed = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for story_id, error in pool.map(render, stories):
            if error:
                failed[story_id] = error
                print(f"  ! {story_id}: {error}", file=sys.stderr)
    for topic in edition["topics"]:  # topic image follows its first story
        topic["image"] = next((s["image"] for s in topic["stories"] if s.get("image")), None)
    edition.setdefault("diagnostics", {})["failed_illustrations"] = failed
    edition["diagnostics"]["reused_illustrations"] = len(reused)
    print(f"Illustrations: {len(stories) - len(failed)}/{len(stories)} ({len(reused)} reused from earlier today)")
    return edition


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", default="../site")
    parser.add_argument("--channel", default="", help="edition to illustrate, e.g. intl/en (empty: site root)")
    parser.add_argument("--also", nargs="*", default=[],
                        help="translated channels of the same region that get the same illustrations")
    args = parser.parse_args()
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("GEMINI_API_KEY not set: keeping photos.")
        return 0
    generator = Gemini(key, os.environ.get("ILLUSTRATION_MODEL", "").strip() or DEFAULT_MODEL,
                       os.environ.get("ILLUSTRATION_ASPECT", "").strip() or "9:16")
    site = Path(args.site)
    path = (site / args.channel if args.channel else site) / "edition.json"
    if not path.exists():
        print(f"No edition at {path}; skipping.")
        return 0
    edition = json.loads(path.read_text(encoding="utf-8"))
    import carry_over
    reuse = earlier_pictures(carry_over.default_base_url(), args.channel, edition.get("date", ""))
    illustrate(edition, site, generator, reuse)
    save(edition, path)
    # The same story in another language gets the same picture (story ids match).
    pictures = {s["id"]: s.get("images") for t in edition["topics"] for s in t["stories"]}
    for channel in args.also:
        other_path = site / channel / "edition.json"
        if not other_path.exists():
            continue
        other = json.loads(other_path.read_text(encoding="utf-8"))
        for topic in other["topics"]:
            for story in topic["stories"]:
                # Same picture as the original story; never a news-site photo.
                story["images"] = pictures.get(story["id"]) or []
                story["image"] = story["images"][0] if story["images"] else None
            topic["image"] = next((s["image"] for s in topic["stories"] if s.get("image")), None)
        save(other, other_path)
    return 0  # never fail the edition over illustrations


def save(edition: dict, path: Path) -> None:
    payload = json.dumps(edition, ensure_ascii=False, indent=2)
    path.write_text(payload, encoding="utf-8")
    archived = path.parent / "editions" / f"{edition.get('edition_id', edition['date'])}.json"
    if archived.parent.is_dir():
        archived.write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
