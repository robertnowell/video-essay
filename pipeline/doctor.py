#!/usr/bin/env python3
"""Preflight check for the video-essay pipeline.

Verifies every dependency the pipeline needs BEFORE any paid work starts
(Stages 5b/5c audio+image generation, Stage 5e captioning, Stage 7 publishing).

Usage:
    .venv/bin/python pipeline/doctor.py          # offline checks only
    .venv/bin/python pipeline/doctor.py --live   # also validate keys vs vendor APIs

Exits 0 when every required check passes. Exits 2 with per-item remediation
on any failure. Do not proceed to Stage 5 until this exits 0.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from providers.common import ENV_KEYS, check_env

REQUIRED_BINARIES = [
    ("ffmpeg", "brew install ffmpeg"),
    ("ffprobe", "brew install ffmpeg  # ffprobe ships with ffmpeg"),
]

CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
CHROME_FIX = "install Chrome from https://www.google.com/chrome/ (headless HTML→PNG for Stage 5c images)"

def _youtube_token_path() -> Path:
    """Resolve YouTube token path — mirrors providers/youtube_upload.py::_token_path()."""
    import os as _os
    plugin_data = _os.environ.get("CLAUDE_PLUGIN_DATA")
    if plugin_data:
        return Path(plugin_data) / ".youtube_token.json"
    home_token = Path.home() / ".youtube_token.json"
    pipeline_dir = Path(__file__).resolve().parent
    legacy_token = pipeline_dir / ".youtube_token.json"
    if legacy_token.exists() and not home_token.exists():
        return legacy_token
    return home_token


YOUTUBE_TOKEN_PATH = _youtube_token_path()


def check_chrome() -> tuple[bool, str]:
    """Mirror generate_images.py::_find_chrome() resolution order."""
    for p in CHROME_PATHS:
        if Path(p).exists():
            return True, f"  ✓ {p.split('/')[-1]}"
    for name in ("google-chrome", "chromium", "chromium-browser"):
        if shutil.which(name):
            return True, f"  ✓ {name}"
    return False, f"  ✗ no Chrome/Chromium binary found\n    fix: {CHROME_FIX}"


def check_binary(name: str) -> tuple[bool, str]:
    if shutil.which(name):
        return True, f"  ✓ {name}"
    return False, f"  ✗ {name} — not on PATH"


def check_youtube_token() -> tuple[bool, str]:
    """YouTube OAuth is optional here — only needed for Stage 7 (long-form) / Stage 8 metrics.
    Treat absence as a warning, not a hard failure."""
    if not YOUTUBE_TOKEN_PATH.exists():
        return True, (
            f"  ⚠ {YOUTUBE_TOKEN_PATH} not found — needed for Stage 7 long-form upload\n"
            f"    and Stage 8 YouTube Shorts metrics. First run of publish_youtube.py\n"
            f"    will trigger the OAuth browser flow."
        )
    return True, f"  ✓ {YOUTUBE_TOKEN_PATH.name} present"


def live_validate_key(var: str) -> tuple[bool, str]:
    """Hit the cheapest GET endpoint per vendor to confirm the key is accepted."""
    import os
    import requests  # lazy import — only when --live is passed

    key = os.environ.get(var, "")
    if not key:
        required = ENV_KEYS.get(var, {}).get("required", True)
        if not required:
            return True, f"  ⚠ {var} — not set (optional; skipping live check)"
        return False, f"  ✗ {var} — not set (skipping live check)"

    try:
        if var == "ZAPCAP_API_KEY":
            r = requests.get(
                "https://api.zapcap.ai/templates",
                headers={"x-api-key": key},
                timeout=10,
            )
        elif var == "UPLOADPOST_API_KEY":
            r = requests.get(
                "https://api.upload-post.com/api/uploadposts/me",
                headers={"Authorization": f"Apikey {key}"},
                timeout=10,
            )
        elif var == "OPENAI_API_KEY":
            r = requests.get(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {key}"},
                timeout=10,
            )
        elif var == "ELEVENLABS_API_KEY":
            # User keys may be scoped to text_to_speech only, so GET /voices 401s
            # even on valid keys. POST to TTS with empty body: 401/403 = bad key,
            # anything else (422 unprocessable, 400 bad request) = key accepted.
            r = requests.post(
                "https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM",
                headers={"xi-api-key": key, "Content-Type": "application/json"},
                json={},
                timeout=10,
            )
            if r.status_code not in (401, 403):
                return True, f"  ✓ {var} — accepted by vendor"
            return False, (
                f"  ✗ {var} — vendor rejected the key (HTTP {r.status_code}).\n"
                f"    Regenerate at {ENV_KEYS[var]['dashboard']} and update ~/.zshrc."
            )
        elif var == "GEMINI_API_KEY":
            r = requests.get(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={key}",
                timeout=10,
            )
        else:
            return True, f"  ⚠ {var} — no live check defined, assuming ok"
    except requests.RequestException as e:
        return False, f"  ✗ {var} — live check failed (network): {e}"

    if r.status_code in (200, 201):
        return True, f"  ✓ {var} — accepted by vendor"
    if r.status_code in (401, 403):
        return False, (
            f"  ✗ {var} — vendor rejected the key (HTTP {r.status_code}).\n"
            f"    Regenerate at {ENV_KEYS[var]['dashboard']} and update ~/.zshrc."
        )
    return False, f"  ✗ {var} — unexpected HTTP {r.status_code}: {r.text[:200]}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Preflight check for the video-essay pipeline")
    parser.add_argument(
        "--live",
        action="store_true",
        help="validate API keys against vendor endpoints (requires network)",
    )
    args = parser.parse_args()

    all_ok = True
    print("=== video-essay preflight ===\n")

    print("Environment variables:")
    for var in ENV_KEYS:
        ok, msg = check_env(var)
        print(msg)
        if not ok:
            all_ok = False
    print()

    print("Binaries:")
    for name, fix in REQUIRED_BINARIES:
        ok, msg = check_binary(name)
        print(msg)
        if not ok:
            print(f"    fix: {fix}")
            all_ok = False
    ok, msg = check_chrome()
    print(msg)
    if not ok:
        all_ok = False
    print()

    print("OAuth:")
    ok, msg = check_youtube_token()
    print(msg)
    print()

    if args.live:
        print("Live vendor checks:")
        for var in ENV_KEYS:
            ok, msg = live_validate_key(var)
            print(msg)
            if not ok:
                all_ok = False
        print()

    if all_ok:
        print("OK — all required checks pass. Safe to proceed to Stage 5.")
        return 0
    else:
        print("FAIL — fix the items above before proceeding to any paid stage.", file=sys.stderr)
        print("  After updating ~/.zshrc, run: source ~/.zshrc && .venv/bin/python pipeline/doctor.py", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
