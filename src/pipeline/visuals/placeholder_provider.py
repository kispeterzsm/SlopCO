"""Pillow-based placeholder visuals provider.

Renders each cue as its description text centered on a colored background
drawn from the channel palette. Zero cost, deterministic, no external deps
beyond Pillow. The MVP fallback before AI image generation lands.
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.pipeline.visuals.providers import (
    VisualRequest,
    VisualResult,
    VisualsProvider,
)

logger = logging.getLogger(__name__)


_DEFAULT_PALETTE = [
    "#1a1a2e",
    "#16213e",
    "#0f3460",
    "#533483",
    "#e94560",
    "#f5f5f5",
]

_FONT_CANDIDATES = [
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]


class PlaceholderProvider(VisualsProvider):
    """Renders text-on-colored-background PNGs via Pillow."""

    @property
    def name(self) -> str:
        return "placeholder"

    def is_available(self) -> bool:
        try:
            import PIL  # noqa: F401
            return True
        except ImportError:
            return False

    def generate(self, request: VisualRequest) -> VisualResult:
        from PIL import Image, ImageDraw

        palette = request.config.palette or _DEFAULT_PALETTE
        bg_hex = palette[request.index % len(palette)]
        bg_rgb = _hex_to_rgb(bg_hex)
        fg_rgb = _readable_foreground(bg_rgb)

        width, height = request.config.resolution
        image = Image.new("RGB", (width, height), bg_rgb)
        draw = ImageDraw.Draw(image)

        font_size = max(24, height // 12)
        font = _load_font(font_size)

        max_text_width = int(width * 0.8)
        lines = _wrap_text(draw, request.description or "(no description)", font, max_text_width)

        line_heights = [_line_height(draw, line, font) for line in lines]
        line_gap = font_size // 4
        total_height = sum(line_heights) + line_gap * max(0, len(lines) - 1)
        y = (height - total_height) // 2

        for line, lh in zip(lines, line_heights):
            bbox = draw.textbbox((0, 0), line, font=font)
            line_width = bbox[2] - bbox[0]
            x = (width - line_width) // 2
            draw.text((x, y), line, fill=fg_rgb, font=font)
            y += lh + line_gap

        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(request.output_path, format="PNG")

        logger.debug(
            "Rendered visual %d -> %s (%dx%d, bg=%s)",
            request.index,
            request.output_path,
            width,
            height,
            bg_hex,
        )

        return VisualResult(index=request.index, image_path=request.output_path)


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _readable_foreground(bg: tuple[int, int, int]) -> tuple[int, int, int]:
    # Relative luminance per WCAG; bright backgrounds get dark text, dark get white.
    r, g, b = (c / 255.0 for c in bg)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (30, 30, 30) if luminance > 0.55 else (245, 245, 245)


def _load_font(size: int):
    from PIL import ImageFont

    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(draw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]

    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _line_height(draw, line: str, font) -> int:
    bbox = draw.textbbox((0, 0), line or "Ay", font=font)
    return bbox[3] - bbox[1]
