"""OpenAI TTS provider (fallback). tts-1-hd, chunked by paragraph.

Generates one audio file per paragraph, measures each duration via ffprobe,
ffmpeg-concats into audio.mp3, and writes a per-paragraph timings sidecar
(audio_timings.json) for downstream image-sync. Same contract as
tts_elevenlabs.py — providers are interchangeable.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from openai import OpenAI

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


def synthesize(paragraphs: list[str], out_path: Path) -> None:
    cfg = load_config()["audio"]["openai"]
    client = OpenAI(api_key=require_env("OPENAI_API_KEY"))

    episode_dir = out_path.parent
    parts_dir = episode_dir / "audio_parts"
    parts_dir.mkdir(parents=True, exist_ok=True)

    model = cfg.get("model", "tts-1-hd")
    voice = cfg.get("voice", "onyx")

    part_paths: list[Path] = []
    part_durations: list[float] = []

    for i, para in enumerate(paragraphs):
        part_path = parts_dir / f"p{i + 1:03d}.mp3"
        part_partial = parts_dir / f"p{i + 1:03d}.mp3.partial"

        if part_path.exists() and part_path.stat().st_size > 0:
            duration = _ffprobe_duration(part_path)
            part_paths.append(part_path)
            part_durations.append(duration)
            print(f"  [{i + 1}/{len(paragraphs)}] cached ({duration:.2f}s, {len(para)} chars)")
            continue

        print(f"  [{i + 1}/{len(paragraphs)}] generating {len(para)} chars...", flush=True)
        with client.audio.speech.with_streaming_response.create(
            model=model,
            voice=voice,
            input=para,
            response_format="mp3",
        ) as response:
            with part_partial.open("wb") as f:
                for chunk in response.iter_bytes():
                    f.write(chunk)
        os.replace(part_partial, part_path)

        duration = _ffprobe_duration(part_path)
        part_paths.append(part_path)
        part_durations.append(duration)
        print(f"       {duration:.2f}s", flush=True)

    # Concat parts into final audio.mp3.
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

    # Write timings sidecar.
    timings = {
        "audio_path": out_path.name,
        "voice_id": voice,
        "model": model,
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

    (episode_dir / "audio_timings.json").write_text(json.dumps(timings, indent=2))

    print(f"  wrote {out_path} ({timings['total_duration']:.2f}s total)")
