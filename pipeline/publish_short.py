#!/usr/bin/env python3
"""Publish a short-form video to YouTube Shorts, TikTok, and Instagram Reels.

Usage:
    python publish_short.py <slug> [--platforms youtube,tiktok,instagram] [--yes]

Uses Zernio (zernio.com) as a unified posting API to distribute to all
three platforms in one call. Requires ZERNIO_API_KEY env var.

Setup: sign up at zernio.com, connect your social accounts, export API key.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.common import episode_dir, load_config, parse_script

ZERNIO_BASE = "https://zernio.com/api"


def get_api_key() -> str:
    import os
    key = os.environ.get("ZERNIO_API_KEY", "")
    if not key:
        print(
            "error: ZERNIO_API_KEY not set.\n"
            "Sign up at zernio.com, get your API key, then:\n"
            "  export ZERNIO_API_KEY=sk_...",
            file=sys.stderr,
        )
        sys.exit(2)
    return key


def get_profile_id(api_key: str) -> str:
    """Get the default profile ID."""
    r = requests.get(
        f"{ZERNIO_BASE}/v1/profiles",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    r.raise_for_status()
    profiles = r.json().get("profiles", [])
    for p in profiles:
        if p.get("isDefault"):
            return p["_id"]
    if profiles:
        return profiles[0]["_id"]
    print("error: no Zernio profiles found. Connect accounts at zernio.com/dashboard", file=sys.stderr)
    sys.exit(2)


def publish(
    api_key: str,
    video_path: Path,
    caption: str,
    platforms: list[str],
    profile_id: str,
) -> dict:
    """Upload video and publish to specified platforms via Zernio."""
    headers = {"Authorization": f"Bearer {api_key}"}

    # Step 1: Upload the video file
    print(f"  uploading {video_path.name} ({video_path.stat().st_size / 1024 / 1024:.1f} MB)...")
    with open(video_path, "rb") as f:
        r = requests.post(
            f"{ZERNIO_BASE}/v1/upload",
            headers=headers,
            files={"file": (video_path.name, f, "video/mp4")},
        )
    r.raise_for_status()
    upload_data = r.json()
    media_url = upload_data.get("url") or upload_data.get("mediaUrl") or upload_data.get("fileUrl")
    print(f"  uploaded: {media_url[:80]}..." if media_url else f"  upload response: {json.dumps(upload_data)[:200]}")

    # Step 2: Create post to all platforms
    post_body = {
        "profileId": profile_id,
        "platforms": platforms,
        "text": caption,
        "mediaUrls": [media_url] if media_url else [],
        "type": "reel",  # Tells Zernio this is a short/reel, not a feed post
    }

    # Platform-specific options
    if "instagram" in platforms:
        post_body["instagramOptions"] = {
            "reels": True,
            "shareReelsFeed": True,
        }
    if "youtube" in platforms:
        post_body["youtubeOptions"] = {
            "shorts": True,
        }

    print(f"  posting to {', '.join(platforms)}...")
    r = requests.post(
        f"{ZERNIO_BASE}/v1/posts",
        headers={**headers, "Content-Type": "application/json"},
        json=post_body,
    )
    r.raise_for_status()
    result = r.json()
    print(f"  done: {json.dumps(result, indent=2)[:500]}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish short to YouTube Shorts, TikTok, Instagram Reels")
    parser.add_argument("slug")
    parser.add_argument(
        "--platforms",
        default="youtube,tiktok,instagram",
        help="comma-separated platforms (default: all three)",
    )
    parser.add_argument("--yes", "-y", action="store_true", help="skip confirmation")
    args = parser.parse_args()

    api_key = get_api_key()
    ep = episode_dir(args.slug)
    short_dir = ep / "short"
    video_path = short_dir / "video.mp4"

    if not video_path.exists():
        print(f"error: {video_path} not found", file=sys.stderr)
        return 2

    platforms = [p.strip() for p in args.platforms.split(",")]

    # Build caption from short script
    script_path = short_dir / "script.md"
    if script_path.exists():
        parsed = parse_script(script_path)
        hook = parsed.paragraphs[0][:150] if parsed.paragraphs else ep.name
    else:
        hook = ep.name

    hashtags = "#science #didyouknow #education #fyp #Shorts"
    caption = f"{hook}\n\n{hashtags}"

    size_mb = video_path.stat().st_size / (1024 * 1024)

    print(f"episode:   {ep.name}")
    print(f"video:     {size_mb:.1f} MB")
    print(f"platforms: {', '.join(platforms)}")
    print(f"caption:   {caption[:100]}...")
    print()

    if not args.yes:
        confirm = input(f"Publish to {', '.join(platforms)}? [y/N] ").strip().lower()
        if confirm not in ("y", "yes"):
            print("aborted.")
            return 1

    profile_id = get_profile_id(api_key)
    result = publish(api_key, video_path, caption, platforms, profile_id)

    # Save result
    result_path = short_dir / "publish_result.json"
    result_path.write_text(json.dumps(result, indent=2))
    print(f"\nwrote {result_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
