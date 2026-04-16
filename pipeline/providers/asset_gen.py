"""Programmatic asset generators for video-essay visual cues.

Some visual cues must render with pixel-exact color fidelity — specifically
anything where the cue's *subject is the color itself*. AI image models
(Gemini, DALL-E) cannot reliably reproduce a specific hex value: they always
add ambient lighting, texture, style drift. For cues like "full-frame solid
rectangle of #002FA7" or "a color wheel with Klein blue marked," we render
directly via PIL instead.

All functions in this module write a PNG to `out_path` at the requested size
and return None. Default size is 1920x1080 (full HD) so the video pipeline's
Ken Burns pan/zoom has native-resolution source material.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .thumbnail_text import _resolve_font

# Standard full-HD canvas — matches `video.resolution` in config.toml.
_DEFAULT_SIZE: tuple[int, int] = (1920, 1080)


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def pure_color(
    hex_color: str,
    out_path: Path,
    size: tuple[int, int] = _DEFAULT_SIZE,
) -> None:
    """Solid color field. Nothing else in the frame."""
    Image.new("RGB", size, _hex_to_rgb(hex_color)).save(out_path)


def swatch_montage(
    swatches: list[tuple[str, str]],
    out_path: Path,
    size: tuple[int, int] = _DEFAULT_SIZE,
    bg_color: str = "#0a0a0a",
    label_color: str = "#e6e6e6",
) -> None:
    """Grid of labeled color swatches on a near-black background.

    swatches: list of (label, hex) tuples. 6 swatches → 2 rows × 3 cols.
    """
    canvas_w, canvas_h = size
    img = Image.new("RGB", size, _hex_to_rgb(bg_color))
    draw = ImageDraw.Draw(img)

    n = len(swatches)
    cols = 3 if n >= 3 else n
    rows = math.ceil(n / cols)

    margin_x = int(canvas_w * 0.08)
    margin_y = int(canvas_h * 0.12)
    gap_x = int(canvas_w * 0.04)
    gap_y = int(canvas_h * 0.07)
    cell_w = (canvas_w - 2 * margin_x - (cols - 1) * gap_x) // cols
    cell_h = (canvas_h - 2 * margin_y - (rows - 1) * gap_y) // rows

    label_font_size = max(28, int(cell_h * 0.18))
    label_font = _resolve_font(label_font_size)

    for i, (label, hex_color) in enumerate(swatches):
        row = i // cols
        col = i % cols
        x0 = margin_x + col * (cell_w + gap_x)
        y0 = margin_y + row * (cell_h + gap_y)
        swatch_h = int(cell_h * 0.82)
        draw.rectangle(
            [(x0, y0), (x0 + cell_w, y0 + swatch_h)],
            fill=_hex_to_rgb(hex_color),
        )
        # Label centered under the swatch.
        text_bbox = draw.textbbox((0, 0), label, font=label_font)
        tw = text_bbox[2] - text_bbox[0]
        text_x = x0 + (cell_w - tw) // 2
        text_y = y0 + swatch_h + int(cell_h * 0.04)
        draw.text(
            (text_x, text_y),
            label,
            font=label_font,
            fill=_hex_to_rgb(label_color),
        )

    img.save(out_path)


def gradient_strip(
    stops: list[str],
    marker_hex: str,
    marker_position: float,
    marker_label: str,
    out_path: Path,
    size: tuple[int, int] = _DEFAULT_SIZE,
    bg_color: str = "#0a0a0a",
) -> None:
    """Horizontal gradient strip with a single marker circle.

    stops: list of hex colors for the gradient from left to right (linearly
        interpolated between adjacent stops).
    marker_position: 0.0–1.0 where to place the marker along the strip.
    marker_hex: color of the marker circle (e.g. "#ff0000" for a red dot).
    marker_label: short text label above the marker, e.g. "IKB".
    """
    canvas_w, canvas_h = size
    img = Image.new("RGB", size, _hex_to_rgb(bg_color))
    draw = ImageDraw.Draw(img)

    # Strip geometry — center third of the canvas vertically, 80% wide.
    strip_margin_x = int(canvas_w * 0.10)
    strip_w = canvas_w - 2 * strip_margin_x
    strip_h = int(canvas_h * 0.18)
    strip_y0 = (canvas_h - strip_h) // 2
    strip_x0 = strip_margin_x

    # Render the gradient pixel-column-by-column to get clean interpolation
    # without relying on PIL's linear_gradient.
    n = len(stops) - 1
    for px in range(strip_w):
        t = px / (strip_w - 1) if strip_w > 1 else 0
        segment_f = t * n
        segment_idx = min(int(segment_f), n - 1)
        local_t = segment_f - segment_idx
        a = _hex_to_rgb(stops[segment_idx])
        b = _hex_to_rgb(stops[segment_idx + 1])
        color = tuple(int(a[c] + (b[c] - a[c]) * local_t) for c in range(3))
        draw.line(
            [(strip_x0 + px, strip_y0), (strip_x0 + px, strip_y0 + strip_h)],
            fill=color,
        )

    # Marker circle centered on the strip at marker_position.
    marker_x = strip_x0 + int(strip_w * marker_position)
    marker_y = strip_y0 + strip_h // 2
    marker_r = int(strip_h * 0.65)
    draw.ellipse(
        [
            (marker_x - marker_r, marker_y - marker_r),
            (marker_x + marker_r, marker_y + marker_r),
        ],
        fill=_hex_to_rgb(marker_hex),
        outline=(255, 255, 255),
        width=6,
    )

    # Label above the marker.
    label_font_size = max(36, int(canvas_h * 0.05))
    label_font = _resolve_font(label_font_size)
    text_bbox = draw.textbbox((0, 0), marker_label, font=label_font)
    tw = text_bbox[2] - text_bbox[0]
    th = text_bbox[3] - text_bbox[1]
    draw.text(
        (marker_x - tw // 2, marker_y - marker_r - th - 20),
        marker_label,
        font=label_font,
        fill=(255, 255, 255),
        stroke_width=3,
        stroke_fill=(0, 0, 0),
    )

    img.save(out_path)


def two_squares(
    left_hex: str,
    right_hex: str,
    out_path: Path,
    size: tuple[int, int] = _DEFAULT_SIZE,
    bg_color: str = "#000000",
    left_label: str | None = None,
    right_label: str | None = None,
) -> None:
    """Two equal-sized solid squares side by side on a dark background."""
    canvas_w, canvas_h = size
    img = Image.new("RGB", size, _hex_to_rgb(bg_color))
    draw = ImageDraw.Draw(img)

    square_size = int(min(canvas_w, canvas_h) * 0.42)
    gap = int(canvas_w * 0.06)
    total_w = 2 * square_size + gap
    left_x = (canvas_w - total_w) // 2
    right_x = left_x + square_size + gap
    y = (canvas_h - square_size) // 2

    draw.rectangle(
        [(left_x, y), (left_x + square_size, y + square_size)],
        fill=_hex_to_rgb(left_hex),
    )
    draw.rectangle(
        [(right_x, y), (right_x + square_size, y + square_size)],
        fill=_hex_to_rgb(right_hex),
    )

    if left_label or right_label:
        label_font = _resolve_font(max(36, int(canvas_h * 0.045)))
        if left_label:
            bbox = draw.textbbox((0, 0), left_label, font=label_font)
            tw = bbox[2] - bbox[0]
            draw.text(
                (left_x + (square_size - tw) // 2, y + square_size + 40),
                left_label,
                font=label_font,
                fill=(220, 220, 220),
            )
        if right_label:
            bbox = draw.textbbox((0, 0), right_label, font=label_font)
            tw = bbox[2] - bbox[0]
            draw.text(
                (right_x + (square_size - tw) // 2, y + square_size + 40),
                right_label,
                font=label_font,
                fill=(220, 220, 220),
            )

    img.save(out_path)


def violet_spectrum_with_markers(
    pure_blue_hex: str,
    klein_hex: str,
    out_path: Path,
    size: tuple[int, int] = _DEFAULT_SIZE,
    bg_color: str = "#0a0a0a",
) -> None:
    """A horizontal blue-to-violet spectrum with two markers: pure blue and
    Klein blue. Klein blue's marker is drawn visibly to the right (toward the
    violet end) of the pure-blue marker to match the script's claim that
    Klein blue is violet-leaning in Lab color space.

    This is the cleaner visual equivalent of a color wheel for the "pulled
    toward violet" argument — at video scale, a linear strip reads far more
    clearly than a literal wheel.
    """
    canvas_w, canvas_h = size
    img = Image.new("RGB", size, _hex_to_rgb(bg_color))
    draw = ImageDraw.Draw(img)

    # Blue → violet gradient stops (cyan-ish → pure blue → blue-violet → violet)
    stops = ["#00b4ff", "#0066ff", "#3300ff", "#7a00cc", "#aa00ff"]

    strip_margin_x = int(canvas_w * 0.12)
    strip_w = canvas_w - 2 * strip_margin_x
    strip_h = int(canvas_h * 0.16)
    strip_y0 = int(canvas_h * 0.45)
    strip_x0 = strip_margin_x

    n = len(stops) - 1
    for px in range(strip_w):
        t = px / (strip_w - 1) if strip_w > 1 else 0
        segment_f = t * n
        segment_idx = min(int(segment_f), n - 1)
        local_t = segment_f - segment_idx
        a = _hex_to_rgb(stops[segment_idx])
        b = _hex_to_rgb(stops[segment_idx + 1])
        color = tuple(int(a[c] + (b[c] - a[c]) * local_t) for c in range(3))
        draw.line(
            [(strip_x0 + px, strip_y0), (strip_x0 + px, strip_y0 + strip_h)],
            fill=color,
        )

    # Marker positions: "pure blue" at ~35%, Klein blue at ~48% (visibly right).
    def draw_marker(rel_x: float, label: str, fill_hex: str) -> None:
        mx = strip_x0 + int(strip_w * rel_x)
        my = strip_y0 + strip_h // 2
        mr = int(strip_h * 0.55)
        draw.ellipse(
            [(mx - mr, my - mr), (mx + mr, my + mr)],
            fill=_hex_to_rgb(fill_hex),
            outline=(255, 255, 255),
            width=5,
        )
        label_font = _resolve_font(max(32, int(canvas_h * 0.04)))
        bbox = draw.textbbox((0, 0), label, font=label_font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text(
            (mx - tw // 2, my - mr - th - 18),
            label,
            font=label_font,
            fill=(255, 255, 255),
            stroke_width=3,
            stroke_fill=(0, 0, 0),
        )

    draw_marker(0.35, "pure blue", pure_blue_hex)
    draw_marker(0.48, "Klein blue", klein_hex)

    img.save(out_path)


def bar_comparison(
    out_path: Path,
    size: tuple[int, int] = _DEFAULT_SIZE,
    bg_color: str = "#0a0a0a",
) -> None:
    """Two side-by-side bar charts showing cone-cell activation:

    LEFT: "pure blue" → blue-cell bar full, red-cell bar zero.
    RIGHT: "Klein blue" → blue-cell bar full, red-cell bar partial.

    Both charts have just two bars each (blue and red) labeled by color.
    """
    canvas_w, canvas_h = size
    img = Image.new("RGB", size, _hex_to_rgb(bg_color))
    draw = ImageDraw.Draw(img)

    # Two chart areas side by side
    chart_margin_x = int(canvas_w * 0.08)
    chart_gap = int(canvas_w * 0.08)
    chart_w = (canvas_w - 2 * chart_margin_x - chart_gap) // 2
    chart_h = int(canvas_h * 0.5)
    chart_y_top = int(canvas_h * 0.25)

    title_font = _resolve_font(max(48, int(canvas_h * 0.06)))
    tick_font = _resolve_font(max(28, int(canvas_h * 0.035)))

    charts = [
        ("pure blue", chart_margin_x, 1.0, 0.0),
        ("Klein blue", chart_margin_x + chart_w + chart_gap, 1.0, 0.35),
    ]

    for title, x0, blue_level, red_level in charts:
        # Title above the chart
        bbox = draw.textbbox((0, 0), title, font=title_font)
        tw = bbox[2] - bbox[0]
        draw.text(
            (x0 + (chart_w - tw) // 2, chart_y_top - int(canvas_h * 0.09)),
            title,
            font=title_font,
            fill=(240, 240, 240),
        )

        # Two bars per chart: blue (left), red (right)
        bar_w = int(chart_w * 0.28)
        bar_gap = int(chart_w * 0.12)
        bars_total_w = 2 * bar_w + bar_gap
        bars_x0 = x0 + (chart_w - bars_total_w) // 2
        baseline_y = chart_y_top + chart_h

        for i, (color_hex, level, label) in enumerate(
            [
                ("#002FA7", blue_level, "blue cell"),
                ("#d32f2f", red_level, "red cell"),
            ]
        ):
            bar_x = bars_x0 + i * (bar_w + bar_gap)
            bar_top = baseline_y - int(chart_h * level)
            draw.rectangle(
                [(bar_x, bar_top), (bar_x + bar_w, baseline_y)],
                fill=_hex_to_rgb(color_hex),
                outline=(200, 200, 200),
                width=3,
            )
            # Baseline
            draw.line(
                [(bar_x - 10, baseline_y), (bar_x + bar_w + 10, baseline_y)],
                fill=(150, 150, 150),
                width=3,
            )
            # Label below
            bbox = draw.textbbox((0, 0), label, font=tick_font)
            lw = bbox[2] - bbox[0]
            draw.text(
                (bar_x + (bar_w - lw) // 2, baseline_y + 20),
                label,
                font=tick_font,
                fill=(200, 200, 200),
            )

    img.save(out_path)
