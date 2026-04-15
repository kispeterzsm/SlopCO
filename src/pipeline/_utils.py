"""Shared helpers used across pipeline modules."""

from __future__ import annotations


def parse_resolution(value) -> tuple[int, int]:
    """Parse a resolution value into a (width, height) tuple.

    Accepts None (defaults to 1280x720), a 2-element tuple/list, or a
    string like '1920x1080', '1280 x 720', or '640,360'.
    """
    if value is None:
        return (1280, 720)
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return (int(value[0]), int(value[1]))
    text = str(value).lower().replace(" ", "")
    for sep in ("x", "×", ","):
        if sep in text:
            w, h = text.split(sep, 1)
            return (int(w), int(h))
    raise ValueError(f"Cannot parse resolution: {value!r}")
