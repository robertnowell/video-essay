#!/usr/bin/env python3
"""Generate inline images for an episode.

Usage:
    python generate_images.py <slug> [--style-preset NAME] [--compare] [--limit N]
    python generate_images.py <slug> --provider openai

Visual cue routing:
    [VISUAL: scene prose]              → AI-generated (Gemini/OpenAI)
    [VISUAL: [HTML] ...]               → rendered from html_assets/NNN.html via
                                         headless Chrome (author writes the HTML)
    [VISUAL: [HYBRID: <bg> | TEXT: <overlay> | POS: ... | COLOR: ... | STROKE: ...]]
                                       → AI generates the background (with
                                         "no text" appended), PIL overlays the text

A text-heavy classifier inspects every non-marked brief. If it reads as
text-heavy (docstring/quote/chart/table/diff etc.) and has no marker, the run
STOPS with a loud error telling the author to add `[HTML]` or `[HYBRID]`.
Override with --force-ai when the author genuinely wants AI to attempt text.

Modes:
    default: generate all visual cues at the configured or specified style preset
             into episodes/<slug>/images/NNN.png
    --compare: take the first 5 visual cues and generate each across ALL style presets
               into episodes/<slug>/images/_style_test/<preset>/NNN.png (for A/B picking)
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from providers.common import episode_dir, load_config, parse_script
from providers.thumbnail_text import add_text_overlay


# --- routing helpers -------------------------------------------------------


@dataclass
class HybridBrief:
    bg_prompt: str
    text: str
    position: str
    color: str
    stroke: str


_HYBRID_DEFAULTS = {
    "position": "center-bottom",
    "color": "yellow",
    "stroke": "black",
}


def parse_hybrid_brief(brief: str) -> HybridBrief:
    """Parse `[HYBRID: <bg> | TEXT: <text> | POS: <pos> | COLOR: <c> | STROKE: <s>]`.

    Raises ValueError if the brief is malformed or TEXT is missing.
    """
    # strip outer [HYBRID: ... ] wrapper if present; otherwise expect the inner form
    inner = brief.strip()
    m = re.match(r"\[?HYBRID:\s*(.*?)\]?\s*$", inner, re.DOTALL | re.IGNORECASE)
    if not m:
        raise ValueError(f"malformed [HYBRID:] brief: {brief!r}")
    body = m.group(1).strip()

    fields = {k: v for k, v in _HYBRID_DEFAULTS.items()}
    parts = [p.strip() for p in body.split("|")]
    if not parts:
        raise ValueError(f"[HYBRID:] brief has no content: {brief!r}")

    fields["bg_prompt"] = parts[0]
    for part in parts[1:]:
        if ":" not in part:
            raise ValueError(f"[HYBRID:] field missing ':' separator: {part!r}")
        key, val = part.split(":", 1)
        key = key.strip().lower()
        val = val.strip()
        if key in ("text", "pos", "position", "color", "stroke"):
            fields["position" if key == "pos" else key] = val
        else:
            raise ValueError(f"[HYBRID:] unknown field '{key}'. valid: TEXT, POS, COLOR, STROKE")

    if "text" not in fields or not fields["text"]:
        raise ValueError(f"[HYBRID:] requires a TEXT: field. got: {brief!r}")

    return HybridBrief(
        bg_prompt=fields["bg_prompt"],
        text=fields["text"],
        position=fields["position"],
        color=fields["color"],
        stroke=fields["stroke"],
    )


def _find_chrome() -> str:
    """Locate a headless-capable Chrome/Chromium binary."""
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    raise RuntimeError(
        "no Chrome/Chromium binary found for headless HTML rendering. "
        "install Chrome from https://www.google.com/chrome/ or symlink chromium."
    )


def render_html_asset(html_path: Path, out_path: Path, size: tuple[int, int]) -> None:
    """Render a self-contained HTML file to PNG via headless Chrome."""
    if not html_path.exists():
        raise FileNotFoundError(
            f"[HTML] cue requires {html_path}. Author must write this file before "
            f"running generate_images. See html_assets/ in prior episodes for examples."
        )
    chrome = _find_chrome()
    w, h = size
    subprocess.run(
        [
            chrome,
            "--headless",
            "--disable-gpu",
            f"--screenshot={out_path}",
            f"--window-size={w},{h}",
            "--hide-scrollbars",
            f"file://{html_path.resolve()}",
        ],
        check=True,
        capture_output=True,
    )


# --- text-heavy classifier -------------------------------------------------


_TEXT_HEAVY_KEYWORDS = (
    r"\bdocstring\b",
    r"\bcode\s+(?:block|sample|snippet)\b",
    r"\bverbatim\b",
    r"\bquote\b",
    r"\bdirect\s+quote\b",
    r"\bdiff\b",
    r"\bpie\s+chart\b",
    r"\bbar\s+chart\b",
    r"\bline\s+chart\b",
    r"\bcomparison\s+table\b",
    r"\bdata\s+table\b",
    r"\btimeline\b",
    r"\bheadline\b",
    r"\bscreenshot\s+of\s+(?:a|the)\s+(?:blog|tweet|article|headline|comment|post|issue|PR)\b",
    r"\bterminal\s+output\b",
    r"\bJSON\s+object\b",
    r"\btweet\b",
)


def classify_text_risk(brief: str) -> tuple[bool, list[str]]:
    """Return (is_text_heavy, reasons). True means the brief is at risk of
    requiring clean rendered text that AI image models cannot produce reliably.
    """
    reasons: list[str] = []
    lower = brief.lower()

    for pattern in _TEXT_HEAVY_KEYWORDS:
        if re.search(pattern, lower, re.IGNORECASE):
            reasons.append(f"trigger keyword: {pattern.strip(chr(92)+'b')}")

    quoted = re.findall(r'"([^"]{4,})"', brief)
    if len(quoted) >= 2:
        reasons.append(f"{len(quoted)} quoted strings")
    for q in quoted:
        if len(q.split()) >= 6:
            reasons.append(f'long quoted passage: "{q[:40]}..."')
            break

    return (bool(reasons), reasons)


# --- main -------------------------------------------------------------------


def _run_cue(
    cue,
    out_path: Path,
    html_assets_dir: Path,
    generate_fn,
    preset_suffix: str,
    portrait_suffix: str,
    target_size: tuple[int, int],
    aspect_ratio: str | None,
    force_ai: bool,
) -> None:
    """Route a single cue to AI / HTML / HYBRID and render."""
    brief = cue.brief.strip()

    if brief.upper().startswith("[HTML]"):
        html_path = html_assets_dir / f"{cue.index:03d}.html"
        print(f"  [{cue.index:03d}] HTML → rendering {html_path.name}")
        render_html_asset(html_path, out_path, target_size)
        return

    if brief.upper().startswith("[HYBRID"):
        hb = parse_hybrid_brief(brief)
        bg_prompt = hb.bg_prompt + ". Absolutely no text or letters in the image."
        print(f"  [{cue.index:03d}] HYBRID → AI bg + '{hb.text}' @ {hb.position}")
        generate_fn(
            bg_prompt,
            out_path,
            style_suffix=preset_suffix + portrait_suffix,
            target_size=target_size,
            aspect_ratio=aspect_ratio,
        )
        add_text_overlay(
            out_path,
            hb.text,
            position=hb.position,
            fill=hb.color,
            stroke=hb.stroke,
        )
        return

    # plain AI path — but first run the text-risk classifier
    is_risky, reasons = classify_text_risk(brief)
    if is_risky and not force_ai:
        raise SystemExit(
            f"\nerror: visual cue {cue.index:03d} looks text-heavy and has no routing marker:\n"
            f"       {reasons}\n"
            f"       brief: {brief[:120]}...\n\n"
            f"       AI image models cannot render multi-line text reliably. Pick one:\n"
            f"         (a) add [HTML] prefix to the cue and write html_assets/{cue.index:03d}.html\n"
            f"         (b) convert to [HYBRID: <bg, no text> | TEXT: <overlay words> | POS: ... ]\n"
            f"         (c) re-run with --force-ai if you genuinely want AI to attempt it"
        )

    print(f"  [{cue.index:03d}] AI")
    generate_fn(
        brief,
        out_path,
        style_suffix=preset_suffix + portrait_suffix,
        target_size=target_size,
        aspect_ratio=aspect_ratio,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate inline episode images")
    parser.add_argument("slug")
    parser.add_argument("--style-preset", default=None)
    parser.add_argument("--compare", action="store_true", help="A/B test all presets on first N cues")
    parser.add_argument("--limit", type=int, default=None, help="only generate first N cues")
    parser.add_argument("--compare-count", type=int, default=5, help="# of cues for --compare")
    parser.add_argument("--provider", choices=["gemini", "openai"], default="gemini")
    parser.add_argument("--format", choices=["long", "short"], default="long", help="long (16:9) or short (9:16 portrait)")
    parser.add_argument(
        "--angle",
        choices=["A", "B", "C"],
        default=None,
        help="v4.0 shorts-first: which angle to produce. when set, forces --format short and reads from shorts/<angle>/.",
    )
    parser.add_argument(
        "--force-ai",
        action="store_true",
        help="override the text-heavy classifier and send every unmarked cue to AI",
    )
    args = parser.parse_args()

    cfg = load_config()
    ep = episode_dir(args.slug)

    is_short = args.format == "short" or args.angle is not None
    if args.angle is not None:
        short_root = ep / "shorts" / args.angle
    else:
        short_root = ep / "short"
    script_path = short_root / "script.md" if is_short else ep / "script.md"
    parsed = parse_script(script_path)
    if not parsed.visuals:
        print("error: no [VISUAL: ...] cues found in script.md", file=sys.stderr)
        return 2

    if args.provider == "gemini":
        from providers.image_gemini import generate
    else:
        from providers.image_openai import generate

    # Portrait mode for short-form
    target_size = (1080, 1920) if is_short else (1280, 720)
    portrait_suffix = ", portrait orientation, vertical composition, single centered subject" if is_short else ""
    aspect_ratio = "9:16" if is_short else None

    presets = cfg["style_presets"]

    if args.compare:
        cues = parsed.visuals[: args.compare_count]
        print(f"compare mode: {len(cues)} cues × {len(presets)} presets = {len(cues) * len(presets)} images")
        for preset_name, preset_cfg in presets.items():
            print(f"\n[{preset_name}] {preset_cfg['description']}")
            out_dir = ep / "images" / "_style_test" / preset_name
            out_dir.mkdir(parents=True, exist_ok=True)
            html_assets_dir = (short_root if is_short else ep) / "html_assets"
            for cue in cues:
                out_path = out_dir / f"{cue.index:03d}.png"
                if out_path.exists():
                    print(f"  [{cue.index:03d}] exists, skipping")
                    continue
                try:
                    _run_cue(
                        cue, out_path, html_assets_dir, generate,
                        preset_cfg["prompt_suffix"], portrait_suffix,
                        target_size, aspect_ratio, args.force_ai,
                    )
                except Exception as e:
                    print(f"  [{cue.index:03d}] failed: {e}", file=sys.stderr)
        print("\ncompare complete. pick a winner and re-run without --compare using --style-preset <name>")
        return 0

    # single-style mode
    preset_name = args.style_preset or next(iter(presets))
    if preset_name not in presets:
        print(f"error: unknown style preset '{preset_name}'. available: {list(presets)}", file=sys.stderr)
        return 2
    preset_cfg = presets[preset_name]
    print(f"style: [{preset_name}] {preset_cfg['description']}")

    cues = parsed.visuals
    if args.limit:
        cues = cues[: args.limit]
    images_dir = short_root / "images" if is_short else ep / "images"
    html_assets_dir = (short_root if is_short else ep) / "html_assets"
    print(f"generating {len(cues)} images into {images_dir}")

    images_dir.mkdir(parents=True, exist_ok=True)
    for cue in cues:
        out_path = images_dir / f"{cue.index:03d}.png"
        if out_path.exists():
            print(f"  [{cue.index:03d}] exists, skipping")
            continue
        try:
            _run_cue(
                cue, out_path, html_assets_dir, generate,
                preset_cfg["prompt_suffix"], portrait_suffix,
                target_size, aspect_ratio, args.force_ai,
            )
        except SystemExit:
            raise
        except Exception as e:
            print(f"  [{cue.index:03d}] failed: {e}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
