"""Shared helpers: config loading, path resolution, script parsing."""

from __future__ import annotations

import os
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PIPELINE_DIR = PROJECT_ROOT / "pipeline"
CONFIG_PATH = PIPELINE_DIR / "config.toml"


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("rb") as f:
        return tomllib.load(f)


# Per-key setup guidance. Used by require_env() on missing-key errors and by
# pipeline/doctor.py on preflight. Keep this list in sync with
# references/env_setup.md and .claude-plugin/plugin.json (Phase B).
ENV_KEYS: dict[str, dict[str, str | bool]] = {
    "ZAPCAP_API_KEY": {
        "dashboard": "https://app.zapcap.ai (Settings → API Keys)",
        "used_for": "Stage 5e — animated caption burn-in for shorts",
        "required": True,
    },
    "ELEVENLABS_API_KEY": {
        "dashboard": "https://elevenlabs.io (Profile → API Keys)",
        "used_for": "Stage 5b / 10d — TTS narration",
        "required": True,
    },
    "OPENAI_API_KEY": {
        "dashboard": "https://platform.openai.com/api-keys",
        "used_for": "Stage 5c / 10e — image generation fallback; Stage 5b if tts_provider=openai",
        "required": False,
    },
    "GEMINI_API_KEY": {
        "dashboard": "https://aistudio.google.com/apikey",
        "used_for": "Stage 5c / 5d / 10e — image + thumbnail generation (default provider)",
        "required": True,
    },
    "UPLOADPOST_API_KEY": {
        "dashboard": "https://upload-post.com (Account → API Keys)",
        "used_for": "Stage 7 — publish shorts to IG Reels + TikTok; Stage 8 — analytics",
        "required": True,
    },
    "UPLOADPOST_USER": {
        "dashboard": "n/a — this is your Upload-Post account slug (e.g. 'mktg')",
        "used_for": "Stage 7 / 8 — identifies which Upload-Post account to post as",
        "required": True,
    },
    "GOOGLE_CLIENT_ID": {
        "dashboard": "https://console.cloud.google.com/apis/credentials (OAuth 2.0 Client IDs → Create → Desktop app)",
        "used_for": "Stage 7 / 10g — YouTube upload OAuth flow (paired with GOOGLE_CLIENT_SECRET)",
        "required": False,
    },
    "GOOGLE_CLIENT_SECRET": {
        "dashboard": "https://console.cloud.google.com/apis/credentials (shown once when you create the OAuth 2.0 client)",
        "used_for": "Stage 7 / 10g — YouTube upload OAuth flow (paired with GOOGLE_CLIENT_ID)",
        "required": False,
    },
}


def env_setup_hint(var: str) -> str:
    """Multi-line remediation string for a missing env var. Used by require_env
    and doctor.py so the format is identical everywhere."""
    info = ENV_KEYS.get(var)
    if info is None:
        return (
            f"  {var} is not set in the environment.\n"
            f"    add it to ~/.zshrc and `source ~/.zshrc`"
        )
    return (
        f"  {var} — not set in environment.\n"
        f"    Purpose: {info['used_for']}\n"
        f"    1. Get your key from {info['dashboard']}\n"
        f"    2. echo 'export {var}=<paste-here>' >> ~/.zshrc && source ~/.zshrc\n"
        f"    3. re-run your command (or `.venv/bin/python pipeline/doctor.py`)"
    )


def check_env(var: str) -> tuple[bool, str]:
    """Non-exiting check used by doctor.py. Returns (ok, message).

    For optional keys (ENV_KEYS[var]['required'] == False), missing is
    reported with ⚠ and ok=True so doctor.py doesn't hard-fail — a user
    who only produces shorts shouldn't be blocked by missing Google
    OAuth creds, which are only needed for YouTube publishing.
    """
    value = os.environ.get(var)
    if value:
        return True, f"  ✓ {var}"
    info = ENV_KEYS.get(var, {})
    required = info.get("required", True)
    if not required:
        return True, f"  ⚠ {var} — not set (optional; needed only for: {info.get('used_for', 'n/a')})"
    return False, f"  ✗ {env_setup_hint(var).lstrip()}"


def require_env(var: str) -> str:
    value = os.environ.get(var)
    if not value:
        print(f"error: {var} is not set.", file=sys.stderr)
        print(env_setup_hint(var), file=sys.stderr)
        sys.exit(2)
    return value


def episode_dir(slug: str) -> Path:
    # Plugin install sets EPISODES_DIR via the SessionStart hook (user's
    # userConfig value). Standalone dev falls back to config.toml's path,
    # which resolves relative to PROJECT_ROOT (the repo checkout).
    episodes_root = os.environ.get("EPISODES_DIR")
    if episodes_root:
        base = Path(episodes_root).expanduser()
    else:
        cfg = load_config()
        base = PROJECT_ROOT / cfg["paths"]["episodes_dir"]
    matches = sorted(base.glob(f"*{slug}*"))
    if not matches:
        print(f"error: no episode matching slug '{slug}' under {base}", file=sys.stderr)
        sys.exit(2)
    if len(matches) > 1:
        print(f"warning: multiple episodes match '{slug}', using {matches[0].name}", file=sys.stderr)
    return matches[0]


# ---- script parsing -------------------------------------------------------


@dataclass
class VisualCue:
    index: int
    brief: str
    paragraph_index: int


@dataclass
class ParsedScript:
    meta: dict[str, Any]
    paragraphs: list[str]  # clean narration text, one per utterance block
    visuals: list[VisualCue]


FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
# Matches [VISUAL: ...] including one level of nested brackets (e.g. [VISUAL: [HTML] ...]).
# The inner alternation accepts either non-bracket chars or a single-level nested [...].
VISUAL_TAG_RE = re.compile(
    r"\[VISUAL:\s*((?:[^\[\]]|\[[^\[\]]*\])*)\]",
    re.IGNORECASE | re.DOTALL,
)
# Same structure — strips any [...] block from narration, handling one level of nesting.
BRACKET_TAG_RE = re.compile(r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]")
H1_RE = re.compile(r"^#\s+.*$", re.MULTILINE)


def parse_script(path: Path) -> ParsedScript:
    """Parse a script.md file into meta, narration paragraphs, and visual cues.

    Strips YAML frontmatter, H1 title, and bracketed tags from narration.
    Associates each VISUAL tag with the paragraph it precedes.
    """
    text = path.read_text()

    meta: dict[str, Any] = {}
    match = FRONTMATTER_RE.match(text)
    if match:
        meta = yaml.safe_load(match.group(1)) or {}
        text = text[match.end():]

    # strip the first H1 title only (we don't narrate it)
    text = H1_RE.sub("", text, count=1)

    paragraphs: list[str] = []
    visuals: list[VisualCue] = []

    # split by blank lines
    blocks = re.split(r"\n\s*\n", text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue

        # extract visual tags attached to this block (they belong to the next narration paragraph)
        for v_match in VISUAL_TAG_RE.finditer(block):
            visuals.append(
                VisualCue(
                    index=len(visuals) + 1,
                    brief=v_match.group(1).strip(),
                    paragraph_index=len(paragraphs),
                )
            )

        # strip all bracket tags from narration
        cleaned = BRACKET_TAG_RE.sub("", block)
        # collapse whitespace
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            paragraphs.append(cleaned)

    return ParsedScript(meta=meta, paragraphs=paragraphs, visuals=visuals)


def build_image_schedule(
    visuals: list[VisualCue],
    paragraph_count: int,
) -> list[int]:
    """Map each paragraph to the 1-indexed image number that should display.

    Sticky: when a paragraph has no new `[VISUAL:]` cue, it reuses the most
    recent preceding image. Paragraphs preceding the first cue (rare) use
    image 1.

    Returned list has length `paragraph_count`; schedule[i] is the image
    number for the (i+1)-th paragraph.
    """
    if not visuals:
        return [1] * paragraph_count

    sorted_visuals = sorted(visuals, key=lambda v: v.paragraph_index)
    schedule: list[int] = []
    current = sorted_visuals[0].index
    v_idx = 0
    for p in range(paragraph_count):
        while (
            v_idx < len(sorted_visuals)
            and sorted_visuals[v_idx].paragraph_index <= p
        ):
            current = sorted_visuals[v_idx].index
            v_idx += 1
        schedule.append(current)
    return schedule


def collapse_schedule(
    schedule: list[int],
    paragraph_durations: list[float],
) -> list[tuple[int, float]]:
    """Merge consecutive same-image paragraphs into single segments.

    Input: parallel lists of image indices and per-paragraph durations.
    Output: list of (image_index, total_hold_seconds) for ffmpeg segment loop.
    Keeps Ken Burns motion smooth across held images instead of resetting zoom.
    """
    if not schedule:
        return []
    if len(schedule) != len(paragraph_durations):
        raise ValueError(
            f"schedule length {len(schedule)} != durations length {len(paragraph_durations)}"
        )
    segments: list[tuple[int, float]] = []
    cur_img = schedule[0]
    cur_dur = paragraph_durations[0]
    for img, dur in zip(schedule[1:], paragraph_durations[1:]):
        if img == cur_img:
            cur_dur += dur
        else:
            segments.append((cur_img, cur_dur))
            cur_img = img
            cur_dur = dur
    segments.append((cur_img, cur_dur))
    return segments
