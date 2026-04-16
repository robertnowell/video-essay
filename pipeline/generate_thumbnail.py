#!/usr/bin/env python3
"""Generate thumbnail variants for an episode.

Usage:
    python generate_thumbnail.py <slug> --brief "subject · composition · mood · palette" [--variants 3]

Reads a thumbnail brief from CLI (or from episodes/<slug>/thumbnail_brief.txt if present)
and generates N variants via nano-banana-pro. Output: thumbnail_N.png in the episode dir.
The user picks the winner and renames it to thumbnail.png.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from providers.common import episode_dir, load_config


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate episode thumbnails")
    parser.add_argument("slug")
    parser.add_argument("--brief", default=None, help="thumbnail visual prompt (AI-generated base)")
    parser.add_argument("--variants", type=int, default=None)
    parser.add_argument("--provider", choices=["gemini", "openai"], default="gemini")
    # Text overlay (rendered by PIL, not the image model — AI image models are
    # unreliable for clean typography at practitioner quality).
    parser.add_argument("--text", default=None,
                        help="overlay text. use '|' for multi-line, e.g. 'A BUG.|IN VISION.'")
    parser.add_argument(
        "--text-position",
        default="upper-left",
        choices=["upper-left", "upper-right", "lower-left", "lower-right", "center", "center-bottom"],
    )
    parser.add_argument("--text-color", default="white")
    parser.add_argument("--text-stroke", default="black")
    parser.add_argument("--text-size", type=int, default=140,
                        help="font size at 1280x720 (auto-scales for larger canvases)")
    parser.add_argument(
        "--aspect",
        default="16:9",
        choices=["16:9", "9:16", "3:4"],
        help="aspect ratio: 16:9 (1280x720, long-form thumbnail, default), "
             "9:16 (1080x1920, Shorts/TikTok cover), 3:4 (1080x1440, Reels profile cover)",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="output filename (relative to episode dir). default: thumbnail_N.png. "
             "use this for shorts covers, e.g. --out shorts/A/covers/cover_reels.png",
    )
    args = parser.parse_args()

    cfg = load_config()
    ep = episode_dir(args.slug)

    brief = args.brief
    if not brief:
        brief_path = ep / "thumbnail_brief.txt"
        if brief_path.exists():
            brief = brief_path.read_text().strip()
    if not brief:
        print("error: supply --brief or create episodes/<slug>/thumbnail_brief.txt", file=sys.stderr)
        return 2

    variants = args.variants or cfg["thumbnail"].get("variants_per_prompt", 3)
    print(f"generating {variants} thumbnail variants for {ep.name}")
    print(f"brief: {brief}")
    if args.text:
        print(f"text overlay: '{args.text}' at {args.text_position}")

    if args.provider == "gemini":
        from providers.image_gemini import generate
    else:
        from providers.image_openai import generate

    # Resolve aspect → canvas size + style hint
    aspect_specs = {
        "16:9": ((1280, 720), "16:9 YouTube thumbnail composition, landscape", "1280x720"),
        "9:16": ((1080, 1920), "9:16 vertical short-form cover composition, portrait", "1080x1920"),
        "3:4":  ((1080, 1440), "3:4 vertical Reels profile-grid cover composition, portrait", "1080x1440"),
    }
    target_size, aspect_phrase, dim_phrase = aspect_specs[args.aspect]

    # Style suffix for the AI base image. Deliberately does NOT ask for text —
    # text is overlaid by PIL afterward because AI image models cannot render
    # clean practitioner-quality typography.
    thumbnail_style = (
        f"{aspect_phrase}, high clarity at small sizes, "
        "off-center focal subject leaving negative space for text overlay, "
        "bold saturated colors, dramatic lighting, no text characters in the image, "
        f"{dim_phrase}"
    )

    if args.text:
        from providers.thumbnail_text import add_text_overlay
    else:
        add_text_overlay = None

    # Output naming. If --out is given, use it directly (single-file mode, ignores --variants).
    # Otherwise default to thumbnail_N.png in the episode dir.
    if args.out:
        if variants != 1:
            print(f"  note: --out specified, forcing variants=1", file=sys.stderr)
            variants = 1
        out_paths = [ep / args.out]
        out_paths[0].parent.mkdir(parents=True, exist_ok=True)
    else:
        out_paths = [ep / f"thumbnail_{i}.png" for i in range(1, variants + 1)]

    for i, out_path in enumerate(out_paths, start=1):
        print(f"\n[variant {i}/{variants}] -> {out_path.relative_to(ep)}")
        try:
            generate(
                brief,
                out_path,
                style_suffix=thumbnail_style,
                target_size=target_size,
                aspect_ratio=args.aspect,
            )
            if add_text_overlay is not None:
                add_text_overlay(
                    image_path=out_path,
                    text=args.text,
                    position=args.text_position,
                    fill=args.text_color,
                    stroke=args.text_stroke,
                    font_size=args.text_size,
                )
        except Exception as e:
            print(f"  failed: {e}", file=sys.stderr)

    if args.out:
        print(f"\ndone. wrote {out_paths[0]}")
    else:
        print(f"\ndone. review {ep}/thumbnail_*.png and rename the winner to thumbnail.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
