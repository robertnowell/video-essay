#!/usr/bin/env python3
"""Prepare and open TikTok upload for a short-form episode.

Usage:
    python publish_tiktok.py <slug>

Validates the video file, prints the caption/hashtags to copy-paste,
and opens TikTok's web uploader in the browser.

Note: Automated TikTok upload is unreliable as of April 2026.
Browser automation tools (tiktok-uploader) are broken, and the official
Content Posting API requires a 2-4 week audit. Manual upload via the
web uploader is the reliable path.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.common import episode_dir, load_config, parse_script


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare TikTok upload for a short")
    parser.add_argument("slug")
    args = parser.parse_args()

    ep = episode_dir(args.slug)
    short_dir = ep / "short"
    video_path = short_dir / "video.mp4"

    if not video_path.exists():
        print(f"error: {video_path} not found. run assemble_video.py --format short first", file=sys.stderr)
        return 2

    # Validate
    size_mb = video_path.stat().st_size / (1024 * 1024)
    print(f"episode:  {ep.name}")
    print(f"video:    {video_path} ({size_mb:.1f} MB)")

    # Get duration
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
            text=True,
        )
        duration = float(out.strip())
        print(f"duration: {duration:.1f}s")
        if duration > 60:
            print(f"warning: {duration:.0f}s exceeds TikTok's 60s recommended max for shorts", file=sys.stderr)
    except Exception:
        print("warning: could not determine duration", file=sys.stderr)

    # Generate caption from script
    script_path = short_dir / "script.md"
    if script_path.exists():
        parsed = parse_script(script_path)
        # Use first sentence as caption hook
        first_para = parsed.paragraphs[0] if parsed.paragraphs else ""
        hook = first_para[:150] if first_para else ep.name
    else:
        hook = ep.name

    hashtags = "#science #education #didyouknow #fyp"
    caption = f"{hook} {hashtags}"

    print(f"\n--- Copy this caption ---")
    print(caption)
    print(f"--- end ---\n")

    # Copy video path to clipboard for easy drag-and-drop
    try:
        subprocess.run(["pbcopy"], input=str(video_path), text=True, check=True)
        print(f"Video path copied to clipboard.")
    except Exception:
        pass

    # Open TikTok upload page
    print("Opening TikTok upload page...")
    subprocess.run(["open", "https://www.tiktok.com/upload"], check=False)

    print(f"\nDrag {video_path.name} into the upload area, paste the caption, and post.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
