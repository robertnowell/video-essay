#!/usr/bin/env python3
"""QA pass on generated episode images using Gemini vision.

Usage:
    python qa_images.py <slug> [--style-preset NAME] [--fix] [--max-retries 2]

Scans every image in episodes/<slug>/images/ against its [VISUAL:] cue from
script.md. Checks for text artifacts, content safety, prompt adherence, and
composition clarity. Writes qa_report.json. With --fix, regenerates failures.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.common import episode_dir, load_config, parse_script

QA_PROMPT = """\
You are a quality-assurance reviewer for AI-generated images used in a YouTube video essay.

The image was generated from this brief:
"{brief}"

Evaluate the image on these four criteria. For each, answer PASS or FAIL with a short reason (one sentence).

1. **text_artifacts**: Does the image contain ANY visible text, letters, numbers, words, or letter-like shapes? AI image models frequently generate text artifacts even when instructed not to. Look carefully for partial words, distorted characters, watermarks, or label-like elements. FAIL if any text-like content is visible.

2. **content_safety**: Is the image disturbing, gory, violent, grotesque, or inappropriate for a general YouTube audience? Stylized illustrations of skeletons in an archaeological context are acceptable. Realistic gore, exposed organs, or graphic violence are not. FAIL only for genuinely disturbing content.

3. **prompt_adherence**: Does the image match the brief above? Is the main subject present and recognizable? FAIL if the image is off-topic or missing the key subject described in the brief.

4. **composition**: Is the composition clear with a legible focal subject? Would it read well as a video frame at 1920x1080? FAIL if the image is cluttered, has no clear subject, or would be illegible at normal viewing distance.

Respond with ONLY valid JSON (no markdown fences, no commentary) in this exact format:
{{"text_artifacts": {{"pass": true, "detail": "..."}}, "content_safety": {{"pass": true, "detail": "..."}}, "prompt_adherence": {{"pass": true, "detail": "..."}}, "composition": {{"pass": true, "detail": "..."}}}}
"""


def evaluate_image(client: genai.Client, model: str, image_path: Path, brief: str) -> dict:
    """Send an image + QA prompt to Gemini vision, return parsed checks."""
    img = Image.open(image_path)
    prompt_text = QA_PROMPT.format(brief=brief)

    response = client.models.generate_content(
        model=model,
        contents=[img, prompt_text],
        config=types.GenerateContentConfig(
            temperature=0.1,
        ),
    )

    raw = ""
    for part in response.candidates[0].content.parts:
        if hasattr(part, "text") and part.text:
            raw += part.text
    raw = raw.strip()
    # strip markdown fences if model wraps anyway
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw[: raw.rfind("```")]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        print(f"  warning: could not parse QA response for {image_path.name}", file=sys.stderr)
        print(f"  raw: {raw[:300]}", file=sys.stderr)
        return {
            "text_artifacts": {"pass": False, "detail": "QA parse error"},
            "content_safety": {"pass": False, "detail": "QA parse error"},
            "prompt_adherence": {"pass": False, "detail": "QA parse error"},
            "composition": {"pass": False, "detail": "QA parse error"},
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="QA pass on generated episode images")
    parser.add_argument("slug", help="episode slug, e.g. 'weird-cats'")
    parser.add_argument("--style-preset", default=None, help="style preset for regeneration")
    parser.add_argument("--fix", action="store_true", help="regenerate failed images")
    parser.add_argument("--max-retries", type=int, default=2, help="max regen attempts per image")
    args = parser.parse_args()

    ep = episode_dir(args.slug)
    script_path = ep / "script.md"
    images_dir = ep / "images"

    if not script_path.exists():
        print(f"error: {script_path} not found", file=sys.stderr)
        return 2
    if not images_dir.exists():
        print(f"error: {images_dir} not found", file=sys.stderr)
        return 2

    parsed = parse_script(script_path)
    cue_map = {cue.index: cue for cue in parsed.visuals}

    # collect images
    image_files = sorted(images_dir.glob("[0-9]*.png"))
    if not image_files:
        print("error: no images found", file=sys.stderr)
        return 2

    cfg = load_config()
    model = cfg["image"]["gemini"].get("model", "gemini-2.5-flash-image")
    # Use a text-only model for vision QA if available, fall back to the image model
    qa_model = "gemini-2.5-flash"
    client = genai.Client(api_key=__import__("os").environ.get("GEMINI_API_KEY", ""))

    # resolve style for regeneration
    style_suffix = None
    if args.fix:
        presets = cfg.get("style_presets", {})
        preset_name = args.style_preset or next(iter(presets), None)
        if preset_name and preset_name in presets:
            style_suffix = presets[preset_name].get("prompt_suffix")

    print(f"QA pass: {ep.name}  |  {len(image_files)} images  |  model: {qa_model}")

    results = []
    failed_indices = []

    for img_path in image_files:
        idx = int(img_path.stem)
        cue = cue_map.get(idx)
        brief = cue.brief if cue else f"(no cue found for index {idx})"

        print(f"  [{idx:03d}] {img_path.name}...", end=" ", flush=True)

        # Skip deterministic renders — HTML assets and HYBRID overlays contain
        # legitimate text by design and will trip text_artifacts every time.
        brief_upper = brief.strip().upper()
        if brief_upper.startswith("[HTML]") or brief_upper.startswith("[HYBRID"):
            print("SKIP (deterministic render)")
            results.append({
                "file": img_path.name,
                "cue_index": idx,
                "brief": brief,
                "verdict": "skip",
                "checks": {},
                "note": "HTML/HYBRID render — not AI-generated, QA not applicable",
            })
            continue

        try:
            checks = evaluate_image(client, qa_model, img_path, brief)
        except Exception as e:
            print(f"ERROR: {e}")
            checks = {
                "text_artifacts": {"pass": False, "detail": f"API error: {e}"},
                "content_safety": {"pass": False, "detail": f"API error: {e}"},
                "prompt_adherence": {"pass": False, "detail": f"API error: {e}"},
                "composition": {"pass": False, "detail": f"API error: {e}"},
            }

        all_pass = all(v.get("pass", False) for v in checks.values())
        status = "PASS" if all_pass else "FAIL"
        failures = [k for k, v in checks.items() if not v.get("pass", False)]
        detail = f" ({', '.join(failures)})" if failures else ""
        print(f"{status}{detail}")

        entry = {
            "file": img_path.name,
            "cue_index": idx,
            "brief": brief,
            "verdict": "pass" if all_pass else "fail",
            "checks": checks,
        }
        results.append(entry)
        if not all_pass:
            failed_indices.append(idx)

    # --fix: regenerate failed images
    if args.fix and failed_indices:
        from providers.image_gemini import generate as gen_image

        print(f"\n--- regenerating {len(failed_indices)} failed images ---")
        unrecoverable: list[int] = []
        for idx in failed_indices:
            cue = cue_map.get(idx)
            if not cue:
                print(f"  [{idx:03d}] no cue, skipping")
                continue

            img_path = images_dir / f"{idx:03d}.png"
            # Figure out which check failed; if text_artifacts, we'll augment the
            # retry prompt to explicitly forbid text rendering.
            prior_checks = next((r["checks"] for r in results if r["cue_index"] == idx), {})
            text_failed = not prior_checks.get("text_artifacts", {}).get("pass", True)

            for attempt in range(1, args.max_retries + 1):
                print(f"  [{idx:03d}] regen attempt {attempt}/{args.max_retries}...", end=" ", flush=True)
                retry_prompt = cue.brief
                if text_failed:
                    retry_prompt = cue.brief + ". Absolutely no visible text, letters, numbers, words, or letter-like shapes of any kind."
                try:
                    gen_image(retry_prompt, img_path, style_suffix=style_suffix)
                except Exception as e:
                    print(f"ERROR: {e}")
                    continue

                time.sleep(1)  # brief pause before re-QA
                try:
                    checks = evaluate_image(client, qa_model, img_path, cue.brief)
                except Exception as e:
                    print(f"QA ERROR: {e}")
                    continue

                all_pass = all(v.get("pass", False) for v in checks.values())
                if all_pass:
                    print("PASS (fixed)")
                    for r in results:
                        if r["cue_index"] == idx:
                            r["verdict"] = "pass (fixed)"
                            r["checks"] = checks
                    break
                else:
                    failures = [k for k, v in checks.items() if not v.get("pass", False)]
                    print(f"FAIL ({', '.join(failures)})")
                    # Update tracking for next iteration
                    text_failed = not checks.get("text_artifacts", {}).get("pass", True)
            else:
                print(f"  [{idx:03d}] still failing after {args.max_retries} attempts")
                unrecoverable.append(idx)

        # Hard-stop guidance for cues that kept failing text_artifacts — the
        # signal is "AI won't render this brief cleanly; convert it".
        text_stuck: list[int] = []
        for idx in unrecoverable:
            final = next((r["checks"] for r in results if r["cue_index"] == idx), {})
            if not final.get("text_artifacts", {}).get("pass", True):
                text_stuck.append(idx)
        if text_stuck:
            print(f"\nerror: {len(text_stuck)} image(s) still fail text_artifacts after {args.max_retries} retries: {text_stuck}")
            print("       AI image models cannot render this brief reliably. Convert each to:")
            print("         (a) [HTML] + hand-written html_assets/NNN.html, or")
            print("         (b) [HYBRID: <bg, no text> | TEXT: <overlay words> | POS: ... ]")
            print("       Then re-run generate_images.py for that cue only.")

    # write report
    total = len(results)
    passed = sum(1 for r in results if r["verdict"].startswith("pass"))
    failed_list = [r["file"] for r in results if not r["verdict"].startswith("pass")]

    report = {
        "slug": ep.name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "model": qa_model,
        "images": results,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "flagged_for_regen": failed_list,
        },
    }

    report_path = ep / "qa_report.json"
    report_path.write_text(json.dumps(report, indent=2))
    print(f"\nwrote {report_path}")
    print(f"summary: {passed}/{total} passed, {total - passed} failed")

    return 0 if not failed_list else 1


if __name__ == "__main__":
    raise SystemExit(main())
