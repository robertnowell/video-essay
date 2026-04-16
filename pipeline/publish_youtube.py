#!/usr/bin/env python3
"""Upload an episode to YouTube.

Usage:
    python publish_youtube.py <slug> [--privacy private|unlisted|public] [--schedule ISO8601]

Reads video.mp4, thumbnail.png, title (from polish.md winner), and
description.md from the episode directory. Uploads via YouTube Data API v3.

Prerequisites (one-time):
    1. Google Cloud project with YouTube Data API v3 enabled
    2. OAuth2 Desktop credentials saved as pipeline/client_secrets.json
    3. pip install google-api-python-client google-auth-oauthlib
    4. First run opens browser for OAuth consent
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.common import episode_dir, load_config


def extract_title_from_polish(polish_path: Path) -> str | None:
    """Extract the winning title from polish.md frontmatter + content."""
    text = polish_path.read_text()
    # parse frontmatter
    fm_match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not fm_match:
        return None
    meta = yaml.safe_load(fm_match.group(1)) or {}
    winner = meta.get("winner")
    if not winner:
        return None

    # find the winning pair's title
    # Look for "# Pair N" or "## N." patterns, then find **Working title:** or title line
    # Simpler: look for all title candidates and pick by winner letter/number
    pairs = re.split(r"\n# Pair ", text)
    if len(pairs) <= 1:
        # try numbered format
        pairs = re.split(r"\n## \d+\.", text)

    # fallback: search for title patterns near the winner marker
    title_pattern = re.compile(r"\*\*(?:Working )?[Tt]itle:\*\*\s*[\"']?(.+?)[\"']?\s*$", re.MULTILINE)
    titles = title_pattern.findall(text)

    if isinstance(winner, int) and winner <= len(titles):
        return titles[winner - 1]
    if isinstance(winner, str):
        idx = ord(winner.upper()) - ord("A")
        if 0 <= idx < len(titles):
            return titles[idx]
    return titles[0] if titles else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload episode to YouTube")
    parser.add_argument("slug", help="episode slug")
    parser.add_argument(
        "--privacy",
        choices=["private", "unlisted", "public"],
        default=None,
        help="privacy status (default from config or 'private')",
    )
    parser.add_argument(
        "--schedule",
        default=None,
        help="ISO 8601 publish time, e.g. '2026-04-15T14:00:00Z' (requires --privacy private)",
    )
    parser.add_argument("--yes", "-y", action="store_true", help="skip confirmation prompt")
    parser.add_argument("--shorts", action="store_true", help="upload as YouTube Short (reads from short/ subdir)")
    args = parser.parse_args()

    ep = episode_dir(args.slug)
    cfg = load_config()
    yt_cfg = cfg.get("youtube", {})

    # resolve files — shorts read from short/ subdir
    base_dir = ep / "short" if args.shorts else ep
    video_path = base_dir / "video.mp4"
    desc_path = ep / "description.md"  # shared with long-form
    polish_path = ep / "polish.md"     # shared with long-form

    missing = []
    if not video_path.exists():
        missing.append(f"{'short/' if args.shorts else ''}video.mp4")
    if not desc_path.exists():
        missing.append("description.md")
    if not polish_path.exists():
        missing.append("polish.md")
    if missing:
        print(f"error: missing files in {ep.name}: {', '.join(missing)}", file=sys.stderr)
        return 2

    # extract metadata
    title = extract_title_from_polish(polish_path)
    if not title:
        print("error: could not extract winning title from polish.md", file=sys.stderr)
        return 2

    description = desc_path.read_text().strip()
    if args.shorts and "#Shorts" not in description:
        description += "\n\n#Shorts"
    tags = yt_cfg.get("tags", ["video essay"])
    category_id = str(yt_cfg.get("category_id", "27"))
    language = yt_cfg.get("default_language", "en")
    privacy = args.privacy or yt_cfg.get("default_privacy", "private")

    video_size_mb = video_path.stat().st_size / (1024 * 1024)

    print(f"episode:  {ep.name}")
    print(f"title:    {title}")
    print(f"privacy:  {privacy}")
    print(f"video:    {video_size_mb:.1f} MB")
    if not args.shorts:
        thumb_path = ep / "thumbnail.png"
        print(f"thumb:    {thumb_path.name}")
    if args.schedule:
        print(f"schedule: {args.schedule}")
    print()

    if not args.yes:
        confirm = input(f"Upload '{title}' as {privacy}? [y/N] ").strip().lower()
        if confirm not in ("y", "yes"):
            print("aborted.")
            return 1

    # import upload module (deferred to avoid import errors if deps not installed)
    try:
        from providers.youtube_upload import (
            get_authenticated_service,
            set_thumbnail,
            upload_video,
        )
    except ImportError as e:
        print(
            f"error: {e}\n"
            "Install: pip install google-api-python-client google-auth-oauthlib",
            file=sys.stderr,
        )
        return 2

    youtube = get_authenticated_service()

    video_id = upload_video(
        youtube,
        video_path=video_path,
        title=title,
        description=description,
        tags=tags,
        category_id=category_id,
        privacy=privacy,
        language=language,
        publish_at=args.schedule,
    )

    if args.shorts:
        print("  (Shorts don't support custom thumbnails — skipped)")
    else:
        thumb_path = ep / "thumbnail.png"
        if thumb_path.exists():
            try:
                set_thumbnail(youtube, video_id, thumb_path)
            except Exception as e:
                print(f"  warning: thumbnail upload failed: {e}", file=sys.stderr)
                print("  (custom thumbnails require channel phone verification)", file=sys.stderr)
                print("  verify at: https://www.youtube.com/verify", file=sys.stderr)

    # Merge into existing upload_result.json rather than overwriting.
    # Long-form and shorts are different uploads and should both persist.
    result_path = ep / "upload_result.json"
    existing = {}
    if result_path.exists():
        try:
            existing = json.loads(result_path.read_text())
        except json.JSONDecodeError:
            existing = {}

    key = "short_youtube" if args.shorts else "long_form"
    existing[key] = {
        "platform": "youtube_shorts" if args.shorts else "youtube",
        "video_id": video_id,
        "url": f"https://youtu.be/{video_id}",
        "studio": f"https://studio.youtube.com/video/{video_id}/edit",
        "title": title,
        "privacy": privacy,
        "schedule": args.schedule,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    result_path.write_text(json.dumps(existing, indent=2))
    print(f"\nwrote {result_path} (key: {key})")
    print(f"video: https://youtu.be/{video_id}")
    print(f"studio: https://studio.youtube.com/video/{video_id}/edit")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
