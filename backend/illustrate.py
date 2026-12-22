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
import re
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


# --- Reusing pictures of the same theme -------------------------------------------------
# A picture costs about $0.03. Stories about the same theme ("stock exchange trading screen",
# "football stadium floodlights") can share one illustration, so before generating a new one
# we look for a picture of a similar theme in the recent editions on the live site.

STOPWORDS = {"a", "an", "the", "of", "at", "in", "on", "with", "and", "for", "to", "close", "up",
             "view", "scene", "shot", "wide", "aerial", "over", "from", "by", "near"}
THEME_THRESHOLD = 0.6   # share of words two picture descriptions have in common (Jaccard)
MIN_SHARED_WORDS = 2    # ...and at least this many words
MAX_USES = 4            # one picture is shown for at most this many stories in recent editions
LIBRARY_EDITIONS = 8    # recent editions per channel that are searched


def theme_tokens(query: str | None) -> frozenset[str]:
    """Words that describe the theme of a picture: lower case, no filler words, no plural 's'."""
    words = re.findall(r"[a-z]+", (query or "").lower())
    return frozenset(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
                     for w in words if w not in STOPWORDS)


def place_of(story: dict) -> str:
    place = (story.get("location") or "").strip().lower()
    return "" if place in ("", "global", "worldwide", "none") else place


def theme_score(a: frozenset[str], b: frozenset[str]) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def picture_key(story: dict) -> str | None:
    q = (story.get("photo_query") or "").strip().lower()
    return f"{q}|{(story.get('location') or '').strip().lower()}" if q else None


def library_entries(edition: dict, base_url: str) -> list[dict]:
    entries = []
    for topic in edition.get("topics", []):
        for story in topic.get("stories", []):
            image = story.get("image") or {}
            tokens = theme_tokens(story.get("photo_query"))
            if tokens and image.get("kind") == "ai" and image.get("url"):
                entries.append({"tokens": tokens, "place": place_of(story), "key": picture_key(story),
                                "query": story["photo_query"].strip(), "location": (story.get("location") or "").strip(),
                                "origin": image.get("origin") or image["url"],
                                "url": f"{base_url}/{image['url']}"})
    return entries


def picture_library(base_url: str | None, channels: list[str], keep: int = LIBRARY_EDITIONS,
                    get=httpx.get) -> list[dict]:
    """Illustrations in the live and recent archived editions of these channels. Every entry:
    theme words, place, absolute URL, `origin` (the first copy of the picture) and `uses`
    (how many stories in these editions show it)."""
    if not base_url:
        return []
    editions, seen = [], set()

    def fetch(url: str):
        try:
            resp = get(url, timeout=30, follow_redirects=True)
            return resp.json() if resp.status_code == 200 else None
        except Exception:
            return None

    for channel in dict.fromkeys(channels):
        remote = f"{base_url}/{channel}" if channel else base_url
        live = fetch(f"{remote}/edition.json")
        if live:
            seen.add((channel, live.get("edition_id")))
            editions.append(live)
        index = fetch(f"{remote}/editions/index.json") or {}
        for edition_id in list(index.get("editions", []))[:keep]:
            if (channel, edition_id) in seen:
                continue
            seen.add((channel, edition_id))
            archived = fetch(f"{remote}/editions/{edition_id}.json")
            if archived:
                editions.append(archived)
        # keep the newest first: live edition, then the archive in index order
    library: dict[str, dict] = {}
    for edition in editions:
        for entry in library_entries(edition, base_url):
            known = library.get(entry["origin"])
            if known:
                known["uses"] += 1
            else:
                library[entry["origin"]] = {**entry, "uses": 1}
    return list(library.values())


def reusable_themes(library: list[dict], limit: int = 60) -> list[str]:
    """Picture descriptions the writer may reuse, least-used first so reuse is spread out.
    A picture with a specific place only fits a story in that same place."""
    lines, seen = [], set()
    for entry in sorted(library, key=lambda e: e["uses"]):
        if entry["uses"] >= MAX_USES or entry["key"] in seen:
            continue
        seen.add(entry["key"])
        place = f' (location: {entry["location"]})' if entry["place"] else ""
        lines.append(f'{entry["query"]}{place}')
    return lines[:limit]


def find_reusable(story: dict, library: list[dict], taken: set[str]) -> dict | None:
    """The picture of the most similar theme that may be used again, or None. The same place
    is required, a picture is used once per edition, and a picture that is already shown for
    MAX_USES stories is retired (unless it is exactly the same story repeated)."""
    tokens, place = theme_tokens(story.get("photo_query")), place_of(story)
    if not tokens:
        return None
    best, best_score = None, 0.0
    for entry in library:
        if entry["origin"] in taken or entry["place"] != place:
            continue
        score = theme_score(tokens, entry["tokens"])
        exact = entry["key"] is not None and entry["key"] == picture_key(story)
        if not exact:
            if score < THEME_THRESHOLD or len(tokens & entry["tokens"]) < MIN_SHARED_WORDS:
                continue
            if entry["uses"] >= MAX_USES:
                continue
        score += 1.0 if exact else 0.0
        if score > best_score or (score == best_score and best and entry["uses"] < best["uses"]):
            best, best_score = entry, score
    return best


def download(url: str) -> bytes:
    response = httpx.get(url, timeout=60, follow_redirects=True)
    response.raise_for_status()
    return response.content


def illustrate(edition: dict, site: Path, generator, library: list[dict] | None = None,
               fetch=download) -> dict:
    edition_id = edition.get("edition_id", edition["date"])
    folder = Path("images") / edition["region"] / edition_id if edition.get("region") else Path("images") / edition_id
    (site / folder).mkdir(parents=True, exist_ok=True)
    stories = [s for t in edition["topics"] for s in t["stories"]]

    # Decide first (one by one) which stories can reuse a picture of the same theme.
    plan, taken = {}, set()
    for story in stories:
        match = find_reusable(story, library or [], taken)
        if match:
            plan[story["id"]] = match
            taken.add(match["origin"])
    reused = []

    def render(story):
        jpeg, origin = None, None
        match = plan.get(story["id"])
        if match:
            try:
                jpeg = fetch(match["url"])
                origin = match["origin"]
                reused.append(story["id"])
            except Exception:
                jpeg, origin = None, None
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
        if origin:
            illustration["origin"] = origin  # the picture this one is a copy of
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
    print(f"Illustrations: {len(stories) - len(failed)}/{len(stories)} ({len(reused)} reused from recent editions)")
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
    library = picture_library(carry_over.default_base_url(), [args.channel, "intl/en", "nl/nl"])
    illustrate(edition, site, generator, library)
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
