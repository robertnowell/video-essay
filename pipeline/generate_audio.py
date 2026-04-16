#!/usr/bin/env python3
"""Generate audio.mp3 for an episode from its script.md.

Usage:
    python generate_audio.py <episode-slug> [--provider elevenlabs|openai]

Reads ~/Projects/video-essays/episodes/<slug>/script.md, strips visual cues and
stage directions, splits by paragraph, and calls the configured TTS provider.
Writes audio.mp3 into the episode directory.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from providers.common import episode_dir, parse_script


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate episode narration audio")
    parser.add_argument("slug", help="episode slug, e.g. 'klein-blue'")
    parser.add_argument(
        "--provider",
        choices=["elevenlabs", "openai"],
        default="elevenlabs",
        help="TTS provider (default: elevenlabs)",
    )
    parser.add_argument("--format", choices=["long", "short"], default="long", help="long or short format")
    parser.add_argument(
        "--angle",
        choices=["A", "B", "C"],
        default=None,
        help="v4.0 shorts-first: which angle to produce. when set, forces --format short and reads from shorts/<angle>/ instead of short/.",
    )
    args = parser.parse_args()

    ep = episode_dir(args.slug)
    is_short = args.format == "short" or args.angle is not None
    if args.angle is not None:
        short_root = ep / "shorts" / args.angle
    else:
        short_root = ep / "short"
    script_path = short_root / "script.md" if is_short else ep / "script.md"
    if not script_path.exists():
        print(f"error: {script_path} not found", file=sys.stderr)
        return 2

    parsed = parse_script(script_path)
    if not parsed.paragraphs:
        print("error: parsed script has zero paragraphs", file=sys.stderr)
        return 2

    total_chars = sum(len(p) for p in parsed.paragraphs)
    total_words = sum(len(p.split()) for p in parsed.paragraphs)
    print(
        f"episode: {ep.name}\n"
        f"  paragraphs: {len(parsed.paragraphs)}\n"
        f"  words:      {total_words}\n"
        f"  chars:      {total_chars}\n"
        f"  provider:   {args.provider}"
    )

    out_dir = short_root if is_short else ep
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "audio.mp3"

    if args.provider == "elevenlabs":
        from providers.tts_elevenlabs import synthesize
    else:
        from providers.tts_openai import synthesize

    # Per-script voice override: scripts may set `voice: <name>` in frontmatter.
    # Resolved against [audio.elevenlabs.voices] registry in config.toml.
    voice_override = parsed.meta.get("voice")
    if args.provider == "elevenlabs" and voice_override:
        synthesize(parsed.paragraphs, out_path, voice_override=voice_override)
    else:
        synthesize(parsed.paragraphs, out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
