"""Upload-Post API provider (https://upload-post.com).

Single integration point for posting AND pulling analytics across
Instagram Reels and TikTok. Replaces the per-platform OAuth dance
(Facebook Graph for IG, TikTok Content Posting API audit for TikTok).

Auth: `Authorization: Apikey <key>` (NOT bearer).
Env: UPLOADPOST_API_KEY

Endpoints used:
- POST  https://api.upload-post.com/api/upload                                    — publish video
- GET   https://api.upload-post.com/api/uploadposts/status?request_id=<id>        — async upload status
- GET   https://api.upload-post.com/api/uploadposts/post-analytics/<request_id>   — per-post metrics
- GET   https://api.upload-post.com/api/uploadposts/me                            — validate key
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Iterable

import requests

BASE = "https://api.upload-post.com/api"
DEFAULT_USER = os.environ.get("UPLOADPOST_USER", "default")


class UploadPostError(RuntimeError):
    pass


def _api_key() -> str:
    key = os.environ.get("UPLOADPOST_API_KEY", "")
    if not key:
        raise UploadPostError(
            "UPLOADPOST_API_KEY env var not set.\n"
            "  1. Get your key from https://upload-post.com (Account → API Keys)\n"
            "  2. export UPLOADPOST_API_KEY=...   (add to ~/.zshrc to persist)\n"
            "  3. re-run."
        )
    return key


def _headers() -> dict:
    return {"Authorization": f"Apikey {_api_key()}"}


def validate_key() -> dict:
    """Hit /me to confirm the API key works. Returns account info dict."""
    r = requests.get(f"{BASE}/uploadposts/me", headers=_headers(), timeout=10)
    r.raise_for_status()
    return r.json()


def upload_video(
    video_path: Path,
    title: str,
    platforms: Iterable[str],
    description: str | None = None,
    user: str = DEFAULT_USER,
    cover_url: str | None = None,
    async_upload: bool = False,
) -> dict:
    """Upload one video to one or more platforms.

    `platforms` are Upload-Post platform names: 'instagram', 'tiktok',
    'youtube', 'linkedin', 'facebook', 'x', 'threads', 'pinterest', 'reddit'.

    Returns the API response dict. For sync uploads (async_upload=False),
    the response includes per-platform `platform_post_id` + `url`. For
    async uploads, the response includes a `request_id` and you must poll
    `wait_for_upload(request_id)` to get the final post IDs.
    """
    if not video_path.exists():
        raise FileNotFoundError(video_path)

    files = {"video": (video_path.name, open(video_path, "rb"), "video/mp4")}
    data = {
        "user": user,
        "title": title,
    }
    # Multi-value field — requests handles list-of-tuples for repeated keys
    multi = []
    for p in platforms:
        multi.append(("platform[]", p))
    if description:
        data["description"] = description
    if cover_url:
        data["cover_url"] = cover_url
    if async_upload:
        data["async_upload"] = "true"

    # Build the final form payload
    payload = list(data.items()) + multi

    r = requests.post(
        f"{BASE}/upload",
        headers=_headers(),
        files=files,
        data=payload,
        timeout=600,  # large videos take time
    )
    files["video"][1].close()

    if r.status_code >= 400:
        raise UploadPostError(
            f"upload-post POST /upload failed ({r.status_code}): {r.text[:500]}"
        )
    return r.json()


def get_status(request_id: str) -> dict:
    """Async upload status by request_id."""
    r = requests.get(
        f"{BASE}/uploadposts/status",
        headers=_headers(),
        params={"request_id": request_id},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()


def wait_for_upload(request_id: str, poll_seconds: int = 5, timeout_seconds: int = 600) -> dict:
    """Poll the status endpoint until the async upload completes (or times out)."""
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        status = get_status(request_id)
        # Schema: status field per platform; "success" / "failed" / "pending"
        results = status.get("results", status)
        all_done = True
        for plat, res in results.items() if isinstance(results, dict) else []:
            if isinstance(res, dict) and res.get("status") in ("pending", "processing", "queued"):
                all_done = False
                break
        if all_done:
            return status
        time.sleep(poll_seconds)
    raise UploadPostError(f"upload-post async upload {request_id} timed out after {timeout_seconds}s")


def get_post_analytics(request_id: str | None = None, platform_post_id: str | None = None) -> dict:
    """Per-post metrics. Pass either request_id (preferred) OR platform_post_id."""
    if not request_id and not platform_post_id:
        raise ValueError("provide request_id or platform_post_id")

    if request_id:
        url = f"{BASE}/uploadposts/post-analytics/{request_id}"
        params = {}
    else:
        url = f"{BASE}/uploadposts/post-analytics"
        params = {"platform_post_id": platform_post_id}

    r = requests.get(url, headers=_headers(), params=params, timeout=15)
    if r.status_code == 404:
        return {"_status": "not_found", "_request_id": request_id, "_platform_post_id": platform_post_id}
    r.raise_for_status()
    return r.json()


def normalize_analytics(raw: dict, platform: str) -> dict:
    """Translate the Upload-Post analytics response shape into the keys
    `analyze_shorts.py` expects: views, plays, reach, avg_watch_time_sec,
    sends, saves, likes, comments, shares.

    The Upload-Post response varies per platform. This is best-effort
    flattening; missing keys come back as None.
    """
    if not raw or raw.get("_status") == "not_found":
        return {"_status": "not_found"}

    # Many shapes possible. Look in common locations.
    p = raw.get(platform) or raw.get("platforms", {}).get(platform) or raw.get("data", {}).get(platform) or raw

    def num(key: str) -> int | None:
        v = p.get(key)
        if v is None:
            return None
        try:
            return int(v)
        except (TypeError, ValueError):
            try:
                return int(float(v))
            except Exception:
                return None

    out = {
        "platform": platform,
        "views":            num("views") or num("plays") or num("video_views") or num("impressions"),
        "plays":            num("plays") or num("video_views"),
        "reach":            num("reach"),
        "avg_watch_time_sec": p.get("avg_watch_time_sec") or p.get("avg_view_duration") or p.get("ig_reels_avg_watch_time"),
        "sends":            num("sends") or num("shares") or num("ig_reels_aggregated_all_plays_count"),
        "saves":            num("saves") or num("saved"),
        "likes":            num("likes"),
        "comments":         num("comments"),
        "_raw":             p,
    }
    return out


if __name__ == "__main__":
    # quick CLI smoke test: validate key + dump /me
    try:
        info = validate_key()
        print(json.dumps(info, indent=2))
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
