#!/usr/bin/env python3
"""Assemble video.mp4 from audio.mp3 + images/ for an episode.

Usage:
    python assemble_video.py <slug>

Reads episodes/<slug>/audio.mp3 (authoritative timing source),
audio_timings.json (per-paragraph durations written by TTS), script.md
(VISUAL cues with paragraph_index), and images/NNN.png (ordered visuals).
Builds a paragraph→image schedule so each image lands on the paragraph
it accompanies; paragraphs without a new [VISUAL:] cue reuse the most
recent preceding image (sticky). Consecutive same-image paragraphs are
merged into a single segment so Ken Burns motion flows smoothly.

Writes video.mp4 to the episode directory.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from providers.common import (
    build_image_schedule,
    collapse_schedule,
    episode_dir,
    load_config,
    parse_script,
)


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    )
    return float(out.strip())


def build_image_list(image_dir: Path) -> list[Path]:
    return sorted(image_dir.glob("[0-9]*.png"))


def build_segments(
    script_path: Path,
    timings_path: Path,
    images: list[Path],
    audio_duration: float,
) -> list[tuple[Path, float]]:
    """Produce ffmpeg segments: (image_path, hold_seconds).

    Uses paragraph durations from audio_timings.json and the sticky-visual
    schedule from script.md. Falls back to even distribution only if the
    sidecar is missing or unusable.
    """
    if not timings_path.exists() or not script_path.exists():
        print(
            f"  warning: missing {timings_path.name} or {script_path.name} — "
            "falling back to even distribution",
            file=sys.stderr,
        )
        equal = audio_duration / len(images)
        return [(img, equal) for img in images]

    data = json.loads(timings_path.read_text())
    paragraphs = data.get("paragraphs", [])
    durations = [float(p["duration"]) for p in paragraphs]
    if not durations:
        print("  warning: audio_timings.json has no paragraphs — using even distribution")
        equal = audio_duration / len(images)
        return [(img, equal) for img in images]

    parsed = parse_script(script_path)
    if not parsed.visuals:
        print("  warning: script.md has no [VISUAL:] cues — using even distribution")
        equal = audio_duration / len(images)
        return [(img, equal) for img in images]

    # Map paragraph i → image index (1-based). Sticky fallback for paragraphs
    # with no new [VISUAL:] cue.
    schedule = build_image_schedule(parsed.visuals, len(paragraphs))

    # Clamp schedule to available images on disk (guards against someone
    # running the assembler before all images have been generated).
    max_on_disk = len(images)
    schedule = [min(idx, max_on_disk) for idx in schedule]

    # Merge consecutive same-image paragraphs — keeps Ken Burns motion smooth
    # through held images instead of restarting zoom each paragraph.
    merged = collapse_schedule(schedule, durations)

    # Resolve image indices to Path objects
    segments: list[tuple[Path, float]] = []
    by_stem = {int(img.stem): img for img in images}
    for img_idx, hold in merged:
        img = by_stem.get(img_idx)
        if not img:
            print(f"  warning: image index {img_idx:03d} not on disk — using closest")
            img = images[min(img_idx - 1, len(images) - 1)]
        segments.append((img, hold))

    total = sum(h for _, h in segments)
    print(
        f"  schedule: {len(paragraphs)} paragraphs → {len(merged)} segments "
        f"across {len(images)} images ({total:.2f}s total)"
    )
    return segments


def main() -> int:
    parser = argparse.ArgumentParser(description="Assemble final episode video")
    parser.add_argument("slug")
    parser.add_argument("--crf", type=int, default=None)
    parser.add_argument("--format", choices=["long", "short"], default="long", help="long (16:9) or short (9:16 portrait)")
    parser.add_argument("--no-captions", action="store_true", help="skip ZapCap caption step (short format only)")
    parser.add_argument(
        "--angle",
        choices=["A", "B", "C"],
        default=None,
        help="v4.0 shorts-first: which angle to assemble. when set, forces --format short and reads from shorts/<angle>/.",
    )
    args = parser.parse_args()

    cfg = load_config()
    is_short = args.format == "short" or args.angle is not None

    if is_short:
        vcfg = {**cfg["video"], **cfg.get("short_form", {})}
    else:
        vcfg = cfg["video"]

    ep = episode_dir(args.slug)
    if args.angle is not None:
        base_dir = ep / "shorts" / args.angle
    elif is_short:
        base_dir = ep / "short"
    else:
        base_dir = ep
    audio_path = base_dir / "audio.mp3"
    image_dir = base_dir / "images"
    out_path = base_dir / "video.mp4"

    if not audio_path.exists():
        print(f"error: {audio_path} not found. run generate_audio.py first", file=sys.stderr)
        return 2
    images = build_image_list(image_dir)
    if not images:
        print(f"error: no NNN.png files in {image_dir}. run generate_images.py first", file=sys.stderr)
        return 2

    # Preflight: fail BEFORE burning ffmpeg work if ZapCap key is missing and
    # captioning is expected. Caller can escape via --no-captions.
    if is_short and not args.no_captions:
        import os
        if not os.environ.get("ZAPCAP_API_KEY"):
            print("error: ZAPCAP_API_KEY is not set — cannot caption shorts.", file=sys.stderr)
            print("  Run: .venv/bin/python pipeline/doctor.py   for setup guidance.", file=sys.stderr)
            print("  Or re-run with --no-captions to accept uncaptioned output", file=sys.stderr)
            print("  (Bible Commandment 3 violation — ~50% retention loss on mute-default platforms).", file=sys.stderr)
            return 2

    # Re-run idempotency: if video_nocaptions.mp4 exists AND is newer than all
    # inputs (audio + images), the ffmpeg work is already done. Skip straight
    # to captioning so a caption retry doesn't re-burn 30-60s of ffmpeg time.
    nocaptions_path = base_dir / "video_nocaptions.mp4"
    skip_ffmpeg = False
    if is_short and not args.no_captions and nocaptions_path.exists():
        nc_mtime = nocaptions_path.stat().st_mtime
        input_mtimes = [audio_path.stat().st_mtime] + [p.stat().st_mtime for p in images]
        if nc_mtime >= max(input_mtimes):
            print(f"found existing {nocaptions_path.name} newer than inputs — skipping ffmpeg, going straight to captioning.")
            skip_ffmpeg = True

    audio_duration = ffprobe_duration(audio_path)
    timings_path = base_dir / "audio_timings.json"
    script_path = base_dir / "script.md"
    segments = build_segments(script_path, timings_path, images, audio_duration)

    print(f"audio: {audio_duration:.2f}s  |  images on disk: {len(images)}  |  segments: {len(segments)}")

    fps = vcfg.get("fps", 30)
    if is_short:
        W, H = "1080", "1920"
    else:
        resolution = vcfg.get("resolution", "1920x1080")
        W, H = resolution.split("x")
    crf = args.crf or vcfg.get("crf", 18)
    fade = vcfg.get("fade_duration", 0.3)
    zoom_rate = vcfg.get("ken_burns_zoom_rate", 0.0005)
    codec = vcfg.get("codec", "libx264")
    acodec = vcfg.get("audio_codec", "aac")
    abr = vcfg.get("audio_bitrate", "192k")

    if not skip_ffmpeg:
        with tempfile.TemporaryDirectory() as tmp_s:
            tmp = Path(tmp_s)
            segments_list = tmp / "segments.txt"
            with segments_list.open("w") as f:
                for i, (img, hold) in enumerate(segments):
                    seg = tmp / f"seg_{i:03d}.mp4"
                    d_frames = int(round(hold * fps))
                    zp_filter = (
                        f"scale=8000:-1,"
                        f"zoompan=z='min(zoom+{zoom_rate},1.15)':"
                        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                        f"d={d_frames}:s={W}x{H}:fps={fps},"
                        f"format=yuv420p"
                    )
                    cmd = [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-loop", "1", "-i", str(img),
                        "-t", f"{hold:.4f}",
                        "-vf", zp_filter,
                        "-r", str(fps),
                        "-c:v", codec, "-crf", str(crf), "-preset", "medium", "-pix_fmt", "yuv420p",
                        str(seg),
                    ]
                    print(f"  [{i + 1}/{len(segments)}] {img.name} → segment ({hold:.2f}s, {d_frames} frames)")
                    subprocess.check_call(cmd)
                    f.write(f"file '{seg.as_posix()}'\n")

            concat_video = tmp / "concat.mp4"
            subprocess.check_call(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", str(segments_list),
                    "-c", "copy", str(concat_video),
                ]
            )

            subprocess.check_call(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-i", str(concat_video),
                    "-i", str(audio_path),
                    "-c:v", "copy",
                    "-c:a", acodec, "-b:a", abr,
                    "-af", f"afade=t=in:d={fade},afade=t=out:st={audio_duration - fade}:d={fade}",
                    "-shortest",
                    str(out_path),
                ]
            )

    if is_short and not args.no_captions:
        # In the normal path, ffmpeg just wrote video.mp4 — rename it to video_nocaptions.mp4
        # so add_captions can consume it. In the idempotent re-run path, nocaptions_path
        # already exists and out_path does not — skip the rename.
        if not skip_ffmpeg:
            out_path.rename(nocaptions_path)
            print(f"\nwrote {nocaptions_path.name}  ({nocaptions_path.stat().st_size / 1e6:.1f} MB)")
        try:
            from providers.zapcap_captions import add_captions
            add_captions(nocaptions_path, out_path)
            print(f"wrote {out_path.name}  ({out_path.stat().st_size / 1e6:.1f} MB) (with captions)")
        except Exception as e:
            print(f"\nERROR: ZapCap captioning failed: {e}", file=sys.stderr)
            print(f"  Audio + image work is preserved as {nocaptions_path.name}.", file=sys.stderr)
            print("  Re-run this exact command after the underlying issue is fixed —", file=sys.stderr)
            print("  the ffmpeg segment work will be skipped and only captioning retried.", file=sys.stderr)
            print("  To accept uncaptioned output, re-run with --no-captions (Bible", file=sys.stderr)
            print("  Commandment 3 violation — expect ~50% retention loss on mute-default platforms).", file=sys.stderr)
            return 2
    else:
        print(f"\nwrote {out_path}  ({out_path.stat().st_size / 1e6:.1f} MB)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
