"""OpenAI DALL-E 3 image provider (fallback)."""

from __future__ import annotations

from pathlib import Path

import requests
from openai import OpenAI

from .common import load_config, require_env


def generate(prompt: str, out_path: Path, style_suffix: str | None = None) -> None:
    cfg = load_config()["image"]["openai"]
    client = OpenAI(api_key=require_env("OPENAI_API_KEY"))

    full_prompt = prompt.strip()
    if style_suffix:
        full_prompt = f"{full_prompt}. Style: {style_suffix}"

    response = client.images.generate(
        model=cfg.get("model", "dall-e-3"),
        prompt=full_prompt,
        size=cfg.get("size", "1792x1024"),
        quality=cfg.get("quality", "standard"),
        n=1,
    )
    url = response.data[0].url
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with out_path.open("wb") as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
    print(f"  wrote {out_path.name}")
