"""PIL-based text overlay for YouTube thumbnails.

Gemini image models are unreliable for rendering clean typography. The
industry standard is: generate the visual via AI, overlay text via PIL
programmatically. That is exactly what this module does.

Typical usage:
    from providers.thumbnail_text import add_text_overlay

    add_text_overlay(
        image_path=Path("thumbnail_1.png"),
        text="A BUG.|IN VISION.",   # pipe-separated for two-line
        position="upper-right",
        font_size=140,
        fill="white",
        stroke="black",
        stroke_width=8,
    )

The base image should be the exact YouTube thumbnail size (1280x720). Font
sizes and safe-area math in this module assume that canvas.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# System-font fallback chain. Search in order; first hit wins. Add paths here
# if deploying on non-macOS. Hard-fail with a clear message if none exist.
_FONT_CANDIDATES: list[tuple[str, str]] = [
    # Preferred: Impact (classic YouTube thumbnail font, condensed sans-serif).
    ("Impact", "/System/Library/Fonts/Supplemental/Impact.ttf"),
    ("Impact", "/Library/Fonts/Impact.ttf"),
    # Fallback: Bebas Neue if the user installed it.
    ("BebasNeue", "/Library/Fonts/BebasNeue-Regular.ttf"),
    ("BebasNeue", "/Users/Shared/Fonts/BebasNeue-Regular.ttf"),
    # Next: Helvetica bold (everywhere on macOS).
    ("Helvetica", "/System/Library/Fonts/Helvetica.ttc"),
    # Last: any sans-serif PIL can find.
    ("Arial", "/Library/Fonts/Arial.ttf"),
    ("Arial", "/System/Library/Fonts/Supplemental/Arial.ttf"),
]


def _resolve_font(font_size: int) -> ImageFont.FreeTypeFont:
    """Walk the fallback chain; return the first font PIL can load at size."""
    for name, path in _FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, font_size)
            except Exception:
                continue
    print(
        "error: no system font found in fallback chain for thumbnail text overlay.\n"
        "       add a .ttf path to _FONT_CANDIDATES in thumbnail_text.py or install Impact",
        file=sys.stderr,
    )
    raise RuntimeError("no system font available for thumbnail text overlay")


# Safe area for 1280x720: keep key elements inside the center 1100x620 so
# nothing clips on desktop. The YouTube duration stamp auto-renders in the
# bottom-right at roughly 180x50 px; reserve that corner.
_SAFE_MARGIN_X_LANDSCAPE = (1280 - 1100) // 2   # = 90
_SAFE_MARGIN_Y_LANDSCAPE = (720 - 620) // 2     # = 50
_DURATION_RESERVE = (180, 50)                   # bottom-right corner, landscape only

# Portrait (Shorts/Reels/TikTok): 1080x1920. ZapCap burns word-by-word
# captions into roughly the bottom 30% of the frame. Any static overlay
# that lands there will collide. Reserve 35% to be safe — pushes
# bottom-anchored text up.
_CAPTION_RESERVE_RATIO = 0.35


def _anchor_for_position(
    position: str,
    text_width: int,
    text_height: int,
    canvas_w: int,
    canvas_h: int,
) -> tuple[int, int]:
    """Return the (x, y) pixel anchor for the text's top-left corner.

    Adapts to portrait vs landscape:
    - landscape: reserves bottom-right for the YouTube duration stamp
    - portrait: reserves the bottom 35% for ZapCap burned-in captions; all
      bottom-anchored positions shift up above that band
    """
    is_portrait = canvas_h > canvas_w
    # Scale safe margins so portrait canvases don't leave tiny borders.
    margin_x = int(canvas_w * _SAFE_MARGIN_X_LANDSCAPE / 1280)
    margin_y = int(canvas_h * _SAFE_MARGIN_Y_LANDSCAPE / 720)
    caption_band = int(canvas_h * _CAPTION_RESERVE_RATIO) if is_portrait else 0

    if position == "upper-left":
        return (margin_x, margin_y)
    if position == "upper-right":
        return (canvas_w - margin_x - text_width, margin_y)
    if position == "center-top":
        # Safe default for portrait shorts — above the caption band, centered.
        return ((canvas_w - text_width) // 2, margin_y)
    if position == "lower-left":
        return (margin_x, canvas_h - margin_y - caption_band - text_height)
    if position == "lower-right":
        x = canvas_w - margin_x - text_width
        reserve_y = _DURATION_RESERVE[1] if not is_portrait else 0
        return (x, canvas_h - margin_y - caption_band - reserve_y - text_height)
    if position == "center":
        return ((canvas_w - text_width) // 2, (canvas_h - text_height) // 2)
    if position == "center-bottom":
        return (
            (canvas_w - text_width) // 2,
            canvas_h - margin_y - caption_band - text_height,
        )
    raise ValueError(
        f"unknown position '{position}'. valid: upper-left, upper-right, "
        "center-top, lower-left, lower-right, center, center-bottom"
    )


def add_text_overlay(
    image_path: Path,
    text: str,
    position: str = "upper-left",
    font_size: int = 140,
    fill: str = "white",
    stroke: str = "black",
    stroke_width: int = 8,
    line_spacing: float = 0.95,
) -> None:
    """Overlay bold sans-serif text onto a thumbnail, in place.

    Args:
        image_path: path to the base thumbnail image. Overwritten in place.
        text: the overlay text. Use a '|' separator for multi-line
            (e.g. "A BUG.|IN VISION." renders two lines).
        position: one of upper-left, upper-right, center-top, lower-left,
            lower-right, center, center-bottom. Respects the YouTube safe
            area + duration-stamp reserve (landscape) or the ZapCap caption
            band (portrait — bottom 35% kept clear).
        font_size: point size at 1280x720. Scales linearly if the image is
            larger (the function checks dimensions and adjusts).
        fill: text fill color (PIL-compatible name or hex).
        stroke: outline color around the text. Usually contrasting to fill.
        stroke_width: outline thickness in pixels.
        line_spacing: line height multiplier for multi-line text.
    """
    img = Image.open(image_path).convert("RGBA")
    canvas_w, canvas_h = img.size

    # If the base is not 1280x720, scale font_size proportionally. Use the
    # MIN of width-scale and height-scale so vertical canvases (1080x1440
    # Reels covers, 1080x1920 Shorts/TikTok covers) don't blow text past
    # the horizontal safe area.
    scale = min(canvas_w / 1280, canvas_h / 720)
    scaled_font_size = max(12, int(font_size * scale))
    scaled_stroke_width = max(1, int(stroke_width * scale))

    lines = text.split("|")
    draw = ImageDraw.Draw(img)

    # Auto-shrink-to-fit: if the widest line exceeds the horizontal safe
    # area, proportionally reduce font+stroke size until it fits. Prevents
    # overflow-clipping on long overlays (e.g. "EARLY CAREER · PhD REQUIRED"
    # at 140pt on 1080-wide portrait canvases would blow past both edges).
    margin_x = int(canvas_w * _SAFE_MARGIN_X_LANDSCAPE / 1280)
    safe_width = canvas_w - 2 * margin_x
    _MIN_FONT_SIZE = 48   # readability floor when sampled at 120px

    font = _resolve_font(scaled_font_size)
    max_line_w = max(
        draw.textbbox((0, 0), line, font=font, stroke_width=scaled_stroke_width)[2]
        - draw.textbbox((0, 0), line, font=font, stroke_width=scaled_stroke_width)[0]
        for line in lines
    )
    if max_line_w > safe_width:
        shrink = (safe_width / max_line_w) * 0.95
        scaled_font_size = max(_MIN_FONT_SIZE, int(scaled_font_size * shrink))
        scaled_stroke_width = max(1, int(scaled_stroke_width * shrink))
        font = _resolve_font(scaled_font_size)
        print(
            f"  overlay shrunk to {scaled_font_size}pt to fit "
            f"{safe_width}px safe width (was overflowing by "
            f"{int((max_line_w - safe_width) / safe_width * 100)}%)",
            file=sys.stderr,
        )

    # Measure total block size (tightest bounding box around all lines).
    line_metrics: list[tuple[str, tuple[int, int, int, int]]] = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font, stroke_width=scaled_stroke_width)
        line_metrics.append((line, bbox))

    line_heights = [bbox[3] - bbox[1] for _, bbox in line_metrics]
    line_widths = [bbox[2] - bbox[0] for _, bbox in line_metrics]
    max_width = max(line_widths)
    total_height = sum(line_heights) + int(
        (len(lines) - 1) * max(line_heights) * (line_spacing - 1)
    )

    origin_x, origin_y = _anchor_for_position(
        position, max_width, total_height, canvas_w, canvas_h
    )

    cursor_y = origin_y
    for (line, bbox), line_height in zip(line_metrics, line_heights):
        # Left-offset by negative bbox[0] to counter any font side-bearing.
        x = origin_x - bbox[0]
        y = cursor_y - bbox[1]
        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill,
            stroke_width=scaled_stroke_width,
            stroke_fill=stroke,
        )
        cursor_y += int(line_height * line_spacing)

    img.convert("RGB").save(image_path)
    print(f"  overlaid text on {image_path.name}: '{text}' at {position}")
