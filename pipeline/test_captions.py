#!/usr/bin/env python3
"""Proof-of-concept: Whisper API → word timestamps → ASS subtitle → ffmpeg burn-in.

Tests the full caption chain on the first 30 seconds of an episode's audio,
composited over a single portrait test image.

Usage:
    python test_captions.py <slug>
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.common import episode_dir

# ── Step 1: Get word-level timestamps from Whisper API ──────────────────────


def get_word_timestamps(audio_path: Path, script_path: Path | None = None) -> list[dict]:
    """Estimate word-level timestamps from paragraph timings + script text.

    We know the exact text (we wrote it) and the exact paragraph durations
    (from audio_timings.json). Distribute each paragraph's duration across
    its words proportionally by character length. No API call needed.
    """
    ep_dir = audio_path.parent
    timings_path = ep_dir / "audio_timings.json"
    if script_path is None:
        script_path = ep_dir / "script.md"

    timings = json.loads(timings_path.read_text())
    from providers.common import parse_script
    parsed = parse_script(script_path)

    words = []
    cumulative_time = 0.0

    for i, para_text in enumerate(parsed.paragraphs):
        if i >= len(timings["paragraphs"]):
            break
        para_duration = timings["paragraphs"][i]["duration"]
        para_words = para_text.split()
        if not para_words:
            cumulative_time += para_duration
            continue

        # Weight by character length (longer words take longer to say)
        char_lengths = [len(w) + 1 for w in para_words]  # +1 for pause between words
        total_chars = sum(char_lengths)

        t = cumulative_time
        for j, word in enumerate(para_words):
            word_duration = para_duration * (char_lengths[j] / total_chars)
            words.append({
                "text": word,
                "start": round(t, 2),
                "end": round(t + word_duration, 2),
            })
            t += word_duration

        cumulative_time += para_duration

    return words


# ── Step 2: Generate ASS subtitle file with karaoke highlighting ────────────


def generate_ass(
    words: list[dict],
    output_path: Path,
    width: int = 1080,
    height: int = 1920,
    max_duration: float | None = None,
):
    """Generate an ASS subtitle file with word-by-word karaoke highlighting.

    Shows a few words at a time. The current word is highlighted yellow,
    other visible words are white. Words appear/disappear as the narration
    progresses.
    """
    if max_duration:
        words = [w for w in words if w["start"] < max_duration]

    # Group words into display chunks of ~6 words
    chunk_size = 6
    chunks = []
    for i in range(0, len(words), chunk_size):
        chunk = words[i : i + chunk_size]
        chunks.append(chunk)

    # ASS header
    header = textwrap.dedent(f"""\
        [Script Info]
        ScriptType: v4.00+
        PlayResX: {width}
        PlayResY: {height}
        WrapStyle: 0

        [V4+ Styles]
        Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
        Style: Default,Arial,72,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,40,40,600,1
        Style: Highlight,Arial,72,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,40,40,600,1

        [Events]
        Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
    """)

    events = []
    for chunk in chunks:
        chunk_start = chunk[0]["start"]
        chunk_end = chunk[-1]["end"]

        # Build the display text with per-word karaoke tags
        parts = []
        for w in chunk:
            # Duration of this word in centiseconds
            dur_cs = int((w["end"] - w["start"]) * 100)
            # {\kf<duration>} is the "fill" karaoke mode — highlights word over duration
            parts.append(f"{{\\kf{dur_cs}}}{w['text']}")

        text = " ".join(parts)

        # Time format: H:MM:SS.cc
        def fmt_time(t: float) -> str:
            h = int(t // 3600)
            m = int((t % 3600) // 60)
            s = t % 60
            return f"{h}:{m:02d}:{s:05.2f}"

        start_str = fmt_time(chunk_start)
        end_str = fmt_time(chunk_end + 0.3)  # slight buffer

        events.append(
            f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{text}"
        )

    output_path.write_text(header + "\n".join(events) + "\n")
    print(f"  wrote {output_path.name} ({len(events)} dialogue events, {len(words)} words)")


# ── Step 3: Create a test portrait image ────────────────────────────────────


def create_test_image(output_path: Path, width: int = 1080, height: int = 1920):
    """Create a simple dark portrait image for testing."""
    img = Image.new("RGB", (width, height), color=(25, 25, 30))
    draw = ImageDraw.Draw(img)
    # Add some visual interest — gradient bar
    for y in range(height):
        r = int(25 + (y / height) * 20)
        b = int(30 + (y / height) * 30)
        draw.line([(0, y), (width, y)], fill=(r, 25, b))
    img.save(output_path)
    print(f"  wrote {output_path.name}")


# ── Step 4: Burn subtitles into video via ffmpeg ────────────────────────────


def burn_captions(
    image_path: Path,
    audio_path: Path,
    ass_path: Path,
    output_path: Path,
    duration: float = 30.0,
):
    """Create a test video: static image + audio + ASS captions."""
    cmd = [
        "ffmpeg",
        "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-i", str(audio_path),
        "-vf", f"scale=1080:1920,ass={ass_path}",
        "-t", str(duration),
        "-c:v", "libx264",
        "-tune", "stillimage",
        "-c:a", "aac",
        "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        str(output_path),
    ]
    print(f"  ffmpeg assembling {duration}s test video...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  ffmpeg error:\n{result.stderr[-500:]}", file=sys.stderr)
        return False
    print(f"  wrote {output_path.name}")
    return True


# ── Main ────────────────────────────────────────────────────────────────────


def main() -> int:
    slug = sys.argv[1] if len(sys.argv) > 1 else "weird-cats"
    ep = episode_dir(slug)
    audio_path = ep / "audio.mp3"
    test_dir = ep / "short" / "_caption_test"
    test_dir.mkdir(parents=True, exist_ok=True)

    test_duration = 30.0  # only test first 30 seconds

    print(f"Caption proof-of-concept: {ep.name} (first {test_duration}s)")

    # Step 1: Whisper
    words_cache = test_dir / "words.json"
    print(f"\n1. Estimating word timestamps from script + paragraph timings...")
    words = get_word_timestamps(audio_path)
    words_cache = test_dir / "words.json"
    words_cache.write_text(json.dumps(words, indent=2))
    print(f"  got {len(words)} words")

    # Show first 10 words as sanity check
    print("  first 10 words:")
    for w in words[:10]:
        print(f"    {w['start']:6.2f}s - {w['end']:6.2f}s : {w['text']}")

    # Step 2: Generate ASS
    print(f"\n2. Generating ASS subtitle file...")
    ass_path = test_dir / "captions.ass"
    generate_ass(words, ass_path, max_duration=test_duration)

    # Step 3: Test image
    print(f"\n3. Creating test portrait image...")
    img_path = test_dir / "test_bg.png"
    create_test_image(img_path)

    # Step 4: Burn
    print(f"\n4. Burning captions into test video...")
    out_path = test_dir / "caption_test.mp4"
    ok = burn_captions(img_path, audio_path, ass_path, out_path, duration=test_duration)

    if ok:
        print(f"\nDone! Review: {out_path}")
        print("Open with: open " + str(out_path))
        return 0
    else:
        print("\nFailed — check ffmpeg output above.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
