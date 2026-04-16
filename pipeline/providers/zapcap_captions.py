"""ZapCap API wrapper for animated caption burn-in.

Uploads a video, runs transcription + captioning with a designer template,
and downloads the result. ~$0.10/min, ~25 seconds processing time.

Setup: export ZAPCAP_API_KEY=<your key>
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

from .common import require_env

BASE_URL = "https://api.zapcap.ai"

# Default template — "Luke" style. Run list_templates() to see all options.
DEFAULT_TEMPLATE = "982ad276-a76f-4d80-a4e2-b8fae0038464"


def list_templates() -> list[dict]:
    """Fetch available caption templates."""
    api_key = require_env("ZAPCAP_API_KEY")
    r = requests.get(f"{BASE_URL}/templates", headers={"x-api-key": api_key})
    r.raise_for_status()
    return r.json()


def add_captions(
    video_path: Path,
    output_path: Path,
    template_id: str = DEFAULT_TEMPLATE,
    language: str = "en",
    dictionary: list[str] | None = None,
    poll_interval: float = 5.0,
    max_wait: float = 300.0,
) -> None:
    """Upload video, add animated captions via ZapCap, download result."""
    api_key = require_env("ZAPCAP_API_KEY")
    headers = {"x-api-key": api_key}

    # 1. Upload video
    print(f"  uploading {video_path.name} to ZapCap...")
    with open(video_path, "rb") as f:
        r = requests.post(
            f"{BASE_URL}/videos",
            headers=headers,
            files={"file": (video_path.name, f, "video/mp4")},
        )
    r.raise_for_status()
    video_id = r.json()["id"]

    # 2. Create captioning task with autoApprove
    task_body = {
        "templateId": template_id,
        "language": language,
        "autoApprove": True,
    }
    if dictionary:
        task_body["dictionary"] = dictionary

    r = requests.post(
        f"{BASE_URL}/videos/{video_id}/task",
        headers={**headers, "Content-Type": "application/json"},
        json=task_body,
    )
    r.raise_for_status()
    task_id = r.json()["taskId"]
    print(f"  captioning (task {task_id[:8]}...)...")

    # 3. Poll for completion
    elapsed = 0.0
    status = "unknown"
    while elapsed < max_wait:
        time.sleep(poll_interval)
        elapsed += poll_interval
        try:
            r = requests.get(
                f"{BASE_URL}/videos/{video_id}/task/{task_id}",
                headers=headers,
                timeout=30,
            )
            r.raise_for_status()
        except (requests.ConnectionError, requests.Timeout) as e:
            print(f"  poll transient error ({type(e).__name__}), retrying…", file=sys.stderr)
            continue
        data = r.json()
        status = data.get("status", "unknown")

        if data.get("downloadUrl"):
            # 4. Download — must follow redirects and stream properly
            dl = requests.get(data["downloadUrl"], allow_redirects=True, stream=True)
            dl.raise_for_status()
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                for chunk in dl.iter_content(chunk_size=1024 * 1024):
                    f.write(chunk)
            size_kb = output_path.stat().st_size / 1024
            print(f"  wrote {output_path.name} ({size_kb:.0f} KB)")
            return

        if status in ("failed", "error"):
            raise RuntimeError(f"ZapCap task failed: {json.dumps(data)[:300]}")

    raise TimeoutError(f"ZapCap task timed out after {max_wait}s (last status: {status})")
