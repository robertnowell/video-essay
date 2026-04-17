"""ElevenLabs TTS provider.

Generates one audio file per paragraph, measures each duration via ffprobe,
concatenates via ffmpeg, and writes a per-paragraph timings sidecar
(audio_timings.json) that downstream tools (assemble_video.py) use to sync
image transitions to actual narration beats instead of even distribution.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from elevenlabs import VoiceSettings
from elevenlabs.client import ElevenLabs

from .common import load_config, require_env


def _ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    )
    return float(out.strip())


def synthesize(paragraphs: list[str], out_path: Path, voice_override: str | None = None) -> None:
    """Generate audio.mp3 for a list of narration paragraphs.

    Per-paragraph mp3s are written to <episode>/audio_parts/p001.mp3 ... and
    a timings sidecar is written to <episode>/audio_timings.json next to
    audio.mp3. Atomic: the final concatenated audio.mp3 is only written after
    all per-paragraph files are successfully generated.

    Args:
        voice_override: optional voice name (matching a key in
            [audio.elevenlabs.voices]) OR a raw 20-char ElevenLabs voice ID.
            If None, falls back to config.audio.elevenlabs.voice_id.
    """
    cfg = load_config()["audio"]["elevenlabs"]
    voices_registry = cfg.get("voices", {})

    if voice_override:
        # Treat short alphanumeric strings as registry lookups; raw IDs are 20 chars.
        if voice_override in voices_registry:
            voice_id = voices_registry[voice_override]
            print(f"  voice override: '{voice_override}' → {voice_id}", file=sys.stderr)
        elif len(voice_override) >= 18 and voice_override.replace("_", "").isalnum():
            voice_id = voice_override
            print(f"  voice override (raw id): {voice_id}", file=sys.stderr)
        else:
            print(
                f"error: voice override '{voice_override}' not found in "
                f"[audio.elevenlabs.voices] registry. available keys: {list(voices_registry)}",
                file=sys.stderr,
            )
            sys.exit(2)
    else:
        voice_id = cfg.get("voice_id", "").strip()

    if not voice_id:
        print(
            "error: no voice_id resolved (script frontmatter has no `voice:`, "
            "and audio.elevenlabs.voice_id is empty in config.toml)",
            file=sys.stderr,
        )
        sys.exit(2)

    client = ElevenLabs(api_key=require_env("ELEVENLABS_API_KEY"))

    settings = VoiceSettings(
        stability=cfg.get("stability", 0.5),
        similarity_boost=cfg.get("similarity_boost", 0.75),
        style=cfg.get("style", 0.35),
        use_speaker_boost=cfg.get("use_speaker_boost", True),
    )
    model_id = cfg.get("model", "eleven_multilingual_v2")

    episode_dir = out_path.parent
    parts_dir = episode_dir / "audio_parts"
    parts_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate per-paragraph mp3s to parts_dir.
    #    Content-hash cache: a part file is reused only if its paired
    #    .sha256 sidecar matches hash(voice_id + model_id + text). When
    #    the script text changes, the hash changes, the cache invalidates,
    #    and the paragraph re-renders. Path-only caching (old behavior) let
    #    stale audio ship after script edits — ep 006 shipped the old C
    #    narration because parts were reused across a rewrite.
    import hashlib

    def _content_key(text: str) -> str:
        h = hashlib.sha256()
        h.update(voice_id.encode("utf-8"))
        h.update(b"\x00")
        h.update(model_id.encode("utf-8"))
        h.update(b"\x00")
        h.update(text.encode("utf-8"))
        return h.hexdigest()

    part_paths: list[Path] = []
    part_durations: list[float] = []
    for i, para in enumerate(paragraphs):
        prev_text = paragraphs[i - 1] if i > 0 else None
        next_text = paragraphs[i + 1] if i + 1 < len(paragraphs) else None

        part_path = parts_dir / f"p{i + 1:03d}.mp3"
        part_partial = parts_dir / f"p{i + 1:03d}.mp3.partial"
        hash_path = parts_dir / f"p{i + 1:03d}.sha256"
        expected_key = _content_key(para)

        if (
            part_path.exists()
            and part_path.stat().st_size > 0
            and hash_path.exists()
            and hash_path.read_text().strip() == expected_key
        ):
            duration = _ffprobe_duration(part_path)
            part_paths.append(part_path)
            part_durations.append(duration)
            print(f"  [{i + 1}/{len(paragraphs)}] cached ({duration:.2f}s, {len(para)} chars)")
            continue

        print(f"  [{i + 1}/{len(paragraphs)}] generating {len(para)} chars...", flush=True)
        stream = client.text_to_speech.convert(
            voice_id=voice_id,
            output_format="mp3_44100_128",
            text=para,
            model_id=model_id,
            voice_settings=settings,
            previous_text=prev_text,
            next_text=next_text,
        )
        with part_partial.open("wb") as f:
            for chunk in stream:
                f.write(chunk)
        os.replace(part_partial, part_path)
        hash_path.write_text(expected_key)

        duration = _ffprobe_duration(part_path)
        part_paths.append(part_path)
        part_durations.append(duration)
        print(f"       {duration:.2f}s", flush=True)

    # 2. Concat all parts into audio.mp3 via ffmpeg concat demuxer.
    #    Explicit `-f mp3` on the output so ffmpeg doesn't try to infer the
    #    format from the temp filename (which failed on `.mp3.partial`).
    concat_list = parts_dir / "concat.txt"
    with concat_list.open("w") as f:
        for p in part_paths:
            f.write(f"file '{p.resolve().as_posix()}'\n")

    out_partial = out_path.parent / (out_path.stem + "_partial.mp3")
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c", "copy", "-f", "mp3", str(out_partial),
        ]
    )
    os.replace(out_partial, out_path)

    # 3. Write the timings sidecar (audio_timings.json).
    timings = {
        "audio_path": out_path.name,
        "voice_id": voice_id,
        "model": model_id,
        "total_duration": sum(part_durations),
        "paragraph_count": len(paragraphs),
        "paragraphs": [],
    }
    cumulative = 0.0
    for i, (dur, para) in enumerate(zip(part_durations, paragraphs)):
        timings["paragraphs"].append(
            {
                "index": i + 1,
                "duration": round(dur, 4),
                "start": round(cumulative, 4),
                "char_count": len(para),
                "part_file": f"audio_parts/p{i + 1:03d}.mp3",
            }
        )
        cumulative += dur

    timings_path = episode_dir / "audio_timings.json"
    timings_path.write_text(json.dumps(timings, indent=2))

    print(f"  wrote {out_path} ({timings['total_duration']:.2f}s total)")
    print(f"  wrote {timings_path.name} ({len(paragraphs)} paragraph timings)")
