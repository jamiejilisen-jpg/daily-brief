"""Keep the audio and illustrations of recent editions on the website.

Each deploy replaces the whole site, and audio is never committed to the repository,
so older editions would lose their voice-over. Before deploying, this copies the
archived JSON and audio of the most recent earlier editions from the live site into
the new site folder. If something can't be fetched, that edition keeps its text-only
copy and the app reads it with the iPhone voice.

    python carry_over.py --site ../site [--keep 8] [--base-url https://owner.github.io/repo]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import httpx


def default_base_url() -> str | None:
    repo = os.environ.get("GITHUB_REPOSITORY", "")  # "owner/name", set by GitHub Actions
    if "/" not in repo:
        return None
    owner, name = repo.split("/", 1)
    return f"https://{owner.lower()}.github.io/{name}"


def asset_paths(edition: dict) -> list[str]:
    """Audio clips and our own images (AI illustrations) that live on this website."""
    clips = [t.get("intro_audio") for t in edition.get("topics", [])]
    clips += [s.get("audio") for t in edition.get("topics", []) for s in t.get("stories", [])]
    clips.append(edition.get("outro_audio"))
    paths = [c["url"] for c in clips if c and c.get("url")]
    for topic in edition.get("topics", []):
        for story in topic.get("stories", []):
            for image in story.get("images") or []:
                url = image.get("url", "")
                if url and not url.startswith(("http://", "https://")) and url not in paths:
                    paths.append(url)
    return paths


def carry_over(site: Path, base_url: str, keep: int, get=httpx.get, channel: str = "") -> list[str]:
    """Returns the edition ids whose audio was carried over. `channel` is e.g. "intl/en";
    empty means the editions at the site root."""
    folder = site / channel if channel else site
    remote = f"{base_url}/{channel}" if channel else base_url
    try:
        ids = json.loads((folder / "editions" / "index.json").read_text())["editions"]
        current = json.loads((folder / "edition.json").read_text()).get("edition_id")
    except (OSError, ValueError, KeyError):
        return []
    carried = []
    for edition_id in [i for i in ids if i != current][:keep]:
        try:
            resp = get(f"{remote}/editions/{edition_id}.json", timeout=20)
            if resp.status_code != 200:
                continue
            edition = resp.json()
            files = {}
            for path in asset_paths(edition):
                audio = get(f"{base_url}/{path}", timeout=30)
                if audio.status_code != 200:
                    raise ValueError(f"missing {path}")
                files[path] = audio.content
        except Exception as exc:  # keep the text-only copy for this edition
            print(f"  - {edition_id}: not carried over ({exc})", file=sys.stderr)
            continue
        if not files:
            continue
        for path, data in files.items():
            target = site / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        (folder / "editions" / f"{edition_id}.json").write_text(json.dumps(edition, ensure_ascii=False, indent=2))
        carried.append(edition_id)
    print(f"Carried over {channel or 'root'}: {len(carried)} earlier edition(s): {', '.join(carried) or 'none'}")
    return carried


def is_own_image(image: dict | None) -> bool:
    """Our own pictures (AI illustrations) live on this website; news-site photos have a full URL."""
    url = (image or {}).get("url", "")
    return bool(url) and not url.startswith(("http://", "https://"))


def strip_outside_photos(edition: dict) -> int:
    """Removes news-site photos from an edition (we only show our own illustrations,
    otherwise the designed card). Returns how many were removed."""
    removed = 0
    for topic in edition.get("topics", []):
        if topic.get("image") and not is_own_image(topic["image"]):
            topic["image"] = None
            removed += 1
        for story in topic.get("stories", []):
            images = story.get("images") or []
            kept = [i for i in images if is_own_image(i)]
            removed += len(images) - len(kept)
            if story.get("image") and not is_own_image(story["image"]):
                removed += 0 if story["image"] in images else 1
                story["image"] = None
            story["images"] = kept
            if story.get("image") is None and kept:
                story["image"] = kept[0]
    return removed


def strip_site(site: Path) -> int:
    """Runs strip_outside_photos over every edition file on the site."""
    total = 0
    for path in list(site.rglob("edition.json")) + list(site.rglob("editions/*.json")):
        if path.name == "index.json":
            continue
        try:
            edition = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        n = strip_outside_photos(edition)
        if n:
            path.write_text(json.dumps(edition, ensure_ascii=False, indent=2))
            total += n
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", default="../site")
    parser.add_argument("--keep", type=int, default=8, help="how many earlier editions keep their audio")
    parser.add_argument("--channel", default="", help="e.g. intl/en (empty: the site root)")
    parser.add_argument("--base-url", default=default_base_url())
    args = parser.parse_args()
    site = Path(args.site)
    if args.base_url:
        carry_over(site, args.base_url.rstrip("/"), args.keep, channel=args.channel)
    removed = strip_site(site)
    print(f"Removed {removed} news-site photo(s); only our own illustrations are published.")
    return 0  # never fail the deploy over older audio


if __name__ == "__main__":
    sys.exit(main())
