"""Pillow-based thumbnail provider.

Renders a gradient or solid background with large bold text overlay.
Zero cost, no external API. The MVP fallback before AI thumbnail generation.
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.pipeline.thumbnail.providers import (
    ThumbnailConfig,
    ThumbnailRequest,
    ThumbnailResult,
    ThumbnailProvider,
)

logger = logging.getLogger(__name__)


_FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/TTF/Impact.ttf",
    "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/noto/NotoSans-Black.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Impact.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/impact.ttf",
]


class PillowThumbnailProvider(ThumbnailProvider):
    """Generates gradient + bold text thumbnails via Pillow."""

    @property
    def name(self) -> str:
        return "pillow-only"

    def is_available(self) -> bool:
        try:
            import PIL  # noqa: F401
            return True
        except ImportError:
            return False

    def generate(self, request: ThumbnailRequest) -> ThumbnailResult:
        from PIL import Image, ImageDraw

        width, height = request.config.size
        bg_hex = request.config.brand_color

        if request.config.background_style == "gradient":
            image = _draw_gradient(width, height, bg_hex)
        else:
            image = Image.new("RGB", (width, height), _hex_to_rgb(bg_hex))

        draw = ImageDraw.Draw(image)

        # Large font for thumbnail readability — target ~1/8 of height
        font_size = max(48, height // 8)
        font = _load_font(font_size)

        text = request.title_text
        max_text_width = int(width * 0.85)
        lines = _wrap_text(draw, text, font, max_text_width)

        line_heights = [_line_height(draw, line, font) for line in lines]
        line_gap = font_size // 3
        total_height = sum(line_heights) + line_gap * max(0, len(lines) - 1)
        y = (height - total_height) // 2

        text_fill = _hex_to_rgb(request.config.text_color)
        outline_fill = _hex_to_rgb(request.config.text_outline_color)
        outline_width = request.config.text_outline_width

        for line, lh in zip(lines, line_heights):
            bbox = draw.textbbox((0, 0), line, font=font)
            line_width = bbox[2] - bbox[0]
            x = (width - line_width) // 2
            draw.text(
                (x, y),
                line,
                fill=text_fill,
                font=font,
                stroke_width=outline_width,
                stroke_fill=outline_fill,
            )
            y += lh + line_gap

        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(request.output_path, format="PNG")

        logger.info(
            "Thumbnail generated: %s (%dx%d)",
            request.output_path,
            width,
            height,
        )

        return ThumbnailResult(thumbnail_path=request.output_path)


def _draw_gradient(width: int, height: int, base_hex: str) -> "Image.Image":
    """Draw a top-to-bottom gradient from dark to the brand color."""
    from PIL import Image

    base_rgb = _hex_to_rgb(base_hex)
    # Darken the top by 60%
    dark_rgb = tuple(max(0, int(c * 0.4)) for c in base_rgb)

    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        ratio = y / max(height - 1, 1)
        r = int(dark_rgb[0] + (base_rgb[0] - dark_rgb[0]) * ratio)
        g = int(dark_rgb[1] + (base_rgb[1] - dark_rgb[1]) * ratio)
        b = int(dark_rgb[2] + (base_rgb[2] - dark_rgb[2]) * ratio)
        for x in range(width):
            pixels[x, y] = (r, g, b)
    return image


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _load_font(size: int):
    from PIL import ImageFont

    for path in _FONT_CANDIDATES_BOLD:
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
