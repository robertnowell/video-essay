#!/usr/bin/env python3
"""Publish all 3 shorts (A, B, C) for an episode to YouTube Shorts + Instagram Reels.

Usage:
    python publish_shorts.py <slug> --all --privacy public      # publish all 3
    python publish_shorts.py <slug> --angle A --privacy public   # publish one
    python publish_shorts.py <slug> --all --stagger 600          # stagger 10 min between angles

Reads `episodes/<slug>/shorts/{A,B,C}/video.mp4` and per-platform covers.
Writes per-angle upload records into `upload_result.json` under `shorts.A.youtube`, etc.

This is the v4.0 multi-angle publisher. The single-short legacy `publish_short.py`
is kept for ep 004 and earlier; new episodes use this one.

TikTok posting is intentionally NOT automated — manual upload via the TikTok app
remains the reliable path. The script logs which file to upload to TikTok at the end.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.common import episode_dir, load_config, parse_script


_H1_RE = __import__("re").compile(r"^#\s+(.+?)\s*$", __import__("re").MULTILINE)


def short_title(short_dir: Path, slug: str, angle_letter: str) -> str:
    """Title for the publish — the H1 of script.md, which is hook-shaped per angle.

    Falls back to a slug-derived stub only if the script's H1 is missing, which
    would itself be a bug worth surfacing in the upload log.
    """
    script_path = short_dir / "script.md"
    if script_path.exists():
        text = script_path.read_text()
        # Skip YAML frontmatter so we match the *content* H1, not anything inside it.
        if text.startswith("---\n"):
            end = text.find("\n---\n", 4)
            if end != -1:
                text = text[end + 5:]
        m = _H1_RE.search(text)
        if m:
            return m.group(1).strip()
    print(f"  warning: no H1 in {script_path}; falling back to stub title", file=sys.stderr)
    return f"{slug.replace('-', ' ').title()} — Angle {angle_letter}"


def derive_caption(short_dir: Path, angle_letter: str, max_chars: int = 150) -> str:
    """Build a caption from the short's script.md hook line."""
    script_path = short_dir / "script.md"
    if not script_path.exists():
        return f"Angle {angle_letter}"
    parsed = parse_script(script_path)
    if not parsed.paragraphs:
        return f"Angle {angle_letter}"
    hook = parsed.paragraphs[0].strip()
    return hook[:max_chars]


def upload_one_angle_youtube(
    youtube,
    angle_letter: str,
    short_dir: Path,
    title: str,
    description: str,
    privacy: str,
    cover_path: Path | None,
) -> dict:
    """Upload one angle's short to YT Shorts. Returns the per-angle upload record."""
    from providers.youtube_upload import upload_video, set_thumbnail

    video_path = short_dir / "video.mp4"
    if not video_path.exists():
        raise FileNotFoundError(f"{video_path} missing")

    # Force #Shorts in description so YouTube classifies as Shorts in the feed
    if "#Shorts" not in description:
        description = description.rstrip() + "\n\n#Shorts"

    print(f"\n[angle {angle_letter}] uploading {video_path.name} ({video_path.stat().st_size / 1e6:.1f} MB) as YT Shorts...")

    video_id = upload_video(
        youtube,
        video_path=video_path,
        title=title,
        description=description,
        tags=["shorts", "video essay"],
        category_id="27",
        privacy=privacy,
        language="en",
    )

    print(f"  video_id: {video_id}  url: https://youtu.be/{video_id}")

    # Set custom cover (Bible Commandment 9: cover matters for profile/Search surfaces)
    if cover_path and cover_path.exists():
        try:
            set_thumbnail(youtube, video_id, cover_path)
            print(f"  cover set: {cover_path.name}")
        except Exception as e:
            print(f"  warning: cover upload failed: {e}", file=sys.stderr)
            print(f"  (custom thumbnails on Shorts require channel verification)", file=sys.stderr)

    return {
        "platform": "youtube_shorts",
        "video_id": video_id,
        "url": f"https://youtu.be/{video_id}",
        "studio": f"https://studio.youtube.com/video/{video_id}/edit",
        "title": title,
        "privacy": privacy,
        "cover_uploaded": cover_path is not None and cover_path.exists(),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }


def upload_one_angle_via_uploadpost(
    angle_letter: str,
    short_dir: Path,
    title: str,
    caption: str,
    platforms: list[str],
) -> dict:
    """Upload one angle's short to IG Reels and/or TikTok via Upload-Post.

    Returns a dict mapping platform → upload record. Each record has
    request_id (use this for analytics pulls) plus per-platform
    platform_post_id and url when the response includes them.
    """
    from providers.upload_post import upload_video, UploadPostError

    video_path = short_dir / "video.mp4"
    print(f"\n[angle {angle_letter}] uploading {video_path.name} ({video_path.stat().st_size / 1e6:.1f} MB) "
          f"to {', '.join(platforms)} via upload-post...")

    # NOTE: cover_url requires a public URL, which we don't yet host. Reels and
    # TikTok will both default to the first frame as the cover (which is what
    # the Bible says matters anyway — see Commandment 2). Once we host covers
    # publicly (e.g., upload to GCS), pass cover_url=<public-url-of-cover>.
    try:
        result = upload_video(
            video_path=video_path,
            title=title[:200],  # TikTok cap
            platforms=platforms,
            description=caption,
            async_upload=False,  # synchronous: response includes platform IDs
        )
    except UploadPostError as e:
        print(f"  upload-post error: {e}", file=sys.stderr)
        return {p: {"error": str(e)} for p in platforms}

    print(f"  response: {json.dumps(result)[:200]}")

    # Upload-Post response varies. Common shapes: {results: {platform: {...}}}
    # or {platform: {...}}. Flatten per-platform records.
    per_platform = {}
    request_id = result.get("request_id") or result.get("id")
    results_block = result.get("results") or {}

    for plat in platforms:
        record = results_block.get(plat) or result.get(plat) or {}
        per_platform[plat if plat != "instagram" else "instagram"] = {
            "platform": "instagram_reels" if plat == "instagram" else plat,
            "request_id": request_id,
            "platform_post_id": record.get("platform_post_id") or record.get("post_id") or record.get("id"),
            "url": record.get("url") or record.get("permalink"),
            "status": record.get("status", "submitted"),
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
            "_raw": record,
        }
    return per_platform


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish 3 shorts (A/B/C) for one episode")
    parser.add_argument("slug")
    parser.add_argument("--all", action="store_true", help="publish all 3 angles")
    parser.add_argument("--angle", choices=["A", "B", "C"], help="publish only one angle")
    parser.add_argument(
        "--privacy",
        choices=["private", "unlisted", "public"],
        default="public",
        help="YouTube privacy setting",
    )
    parser.add_argument(
        "--platforms",
        default="youtube,instagram,tiktok",
        help="comma-separated subset of platforms (default: youtube,instagram,tiktok). "
             "youtube uses the Data API; instagram + tiktok go through Upload-Post.",
    )
    parser.add_argument(
        "--stagger",
        type=int,
        default=900,
        help="seconds between angle uploads (default 900 = 15 min). "
             "Bible: avoids confounding cold-start metrics for the analyze stage.",
    )
    parser.add_argument("--yes", "-y", action="store_true", help="skip confirmation")
    parser.add_argument("--no-stagger", action="store_true", help="upload back-to-back without sleeping")
    args = parser.parse_args()

    if not args.all and not args.angle:
        print("error: pass --all or --angle {A,B,C}", file=sys.stderr)
        return 2

    ep = episode_dir(args.slug)
    shorts_dir = ep / "shorts"
    if not shorts_dir.exists():
        print(f"error: {shorts_dir} not found. produce shorts first.", file=sys.stderr)
        return 2

    angles_to_publish = ["A", "B", "C"] if args.all else [args.angle]
    platforms = [p.strip() for p in args.platforms.split(",")]

    # Pre-flight: confirm all angle dirs + videos exist
    missing = []
    for letter in angles_to_publish:
        ang = shorts_dir / letter
        if not ang.exists():
            missing.append(f"shorts/{letter}/")
        elif not (ang / "video.mp4").exists():
            missing.append(f"shorts/{letter}/video.mp4")
    if missing:
        print(f"error: missing files: {', '.join(missing)}", file=sys.stderr)
        return 2

    print(f"episode:  {ep.name}")
    print(f"angles:   {', '.join(angles_to_publish)}")
    print(f"platforms: {', '.join(platforms)}")
    print(f"privacy:  {args.privacy}")
    print(f"stagger:  {args.stagger}s ({args.stagger // 60}min)" if not args.no_stagger else "stagger: off")

    if not args.yes:
        confirm = input(f"\nPublish? [y/N] ").strip().lower()
        if confirm not in ("y", "yes"):
            print("aborted.")
            return 1

    # Auth YouTube once for all angles
    youtube = None
    if "youtube" in platforms:
        from providers.youtube_upload import get_authenticated_service
        youtube = get_authenticated_service()

    # Load existing upload_result.json (preserve legacy ep 004 keys)
    upload_result_path = ep / "upload_result.json"
    upload_result = {}
    if upload_result_path.exists():
        try:
            upload_result = json.loads(upload_result_path.read_text())
        except json.JSONDecodeError:
            upload_result = {}

    if "shorts" not in upload_result:
        upload_result["shorts"] = {}

    for i, letter in enumerate(angles_to_publish):
        ang_dir = shorts_dir / letter
        title = short_title(ang_dir, args.slug, letter)
        caption = derive_caption(ang_dir, letter)
        description = f"{caption}\n\nAngle {letter} from episode {ep.name}."

        cover_shorts = ang_dir / "covers" / "cover_shorts.png"
        cover_reels = ang_dir / "covers" / "cover_reels.png"

        per_angle = upload_result["shorts"].setdefault(letter, {})

        if "youtube" in platforms:
            try:
                per_angle["youtube"] = upload_one_angle_youtube(
                    youtube,
                    angle_letter=letter,
                    short_dir=ang_dir,
                    title=title,
                    description=description,
                    privacy=args.privacy,
                    cover_path=cover_shorts if cover_shorts.exists() else None,
                )
            except Exception as e:
                print(f"  [angle {letter}] YT upload failed: {e}", file=sys.stderr)
                per_angle["youtube"] = {"error": str(e)}

        # IG + TikTok both go through Upload-Post in a single call
        uploadpost_platforms = []
        if "instagram" in platforms:
            uploadpost_platforms.append("instagram")
        if "tiktok" in platforms:
            uploadpost_platforms.append("tiktok")

        if uploadpost_platforms:
            up_results = upload_one_angle_via_uploadpost(
                angle_letter=letter,
                short_dir=ang_dir,
                title=title,
                caption=caption,
                platforms=uploadpost_platforms,
            )
            for plat, record in up_results.items():
                per_angle[plat] = record

        # Persist after each angle so a partial failure doesn't lose prior work
        upload_result_path.write_text(json.dumps(upload_result, indent=2))
        print(f"  [angle {letter}] persisted to upload_result.json")

        # Stagger between angles (except the last)
        if not args.no_stagger and i < len(angles_to_publish) - 1:
            print(f"\n  sleeping {args.stagger}s before next angle (clean cold-start)...")
            time.sleep(args.stagger)

    print(f"\n{'='*60}")
    print(f"Published {len(angles_to_publish)} short(s) for {ep.name}")
    print(f"Platforms: {', '.join(platforms)}")
    print(f"Run `analyze_shorts.py {args.slug}` after 24 hours to pick the winner.")
    print(f"{'='*60}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
