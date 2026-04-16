"""Gemini image provider (nano-banana-pro).

Uses the google-genai SDK with gemini-2.5-flash-image-preview or
gemini-2.5-flash-image (as available).
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image

from .common import load_config, require_env


def generate(
    prompt: str,
    out_path: Path,
    style_suffix: str | None = None,
    target_size: tuple[int, int] | None = (1280, 720),
    aspect_ratio: str | None = None,
) -> None:
    """Generate one image to out_path. Overwrites if exists.

    Aspect ratio defaults to 16:9 (landscape). Pass aspect_ratio="9:16"
    for portrait/short-form. Resizes the result to target_size.
    """
    cfg = load_config()["image"]["gemini"]
    client = genai.Client(api_key=require_env("GEMINI_API_KEY"))

    full_prompt = prompt.strip()
    if style_suffix:
        full_prompt = f"{full_prompt}. Style: {style_suffix}"

    model = cfg.get("model", "gemini-2.5-flash-image")
    if aspect_ratio is None:
        aspect_ratio = cfg.get("aspect_ratio", "16:9")

    try:
        response = client.models.generate_content(
            model=model,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"],
                image_config=types.ImageConfig(aspect_ratio=aspect_ratio),
            ),
        )
    except Exception as e:
        print(f"  gemini error: {e}", file=sys.stderr)
        raise

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image_found = False
    for part in response.candidates[0].content.parts:
        if getattr(part, "inline_data", None) is not None:
            data = part.inline_data.data
            img = Image.open(io.BytesIO(data))
            if target_size is not None and img.size != target_size:
                img = img.resize(target_size, Image.LANCZOS)
            img.save(out_path)
            image_found = True
            break
    if not image_found:
        print(f"  warning: no image in response for prompt: {full_prompt[:80]}...", file=sys.stderr)
        raise RuntimeError("gemini returned no image")
    print(f"  wrote {out_path.name} ({img.size[0]}x{img.size[1]})")
