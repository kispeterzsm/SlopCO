"""Visuals provider abstraction layer."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from src.pipeline.scriptwriter.providers import _VISUAL_CUE_RE


@dataclass
class VisualConfig:
    """Render settings for a single visual asset."""

    style: str = ""
    aspect_ratio: str = "16:9"
    resolution: tuple[int, int] = (1280, 720)
    palette: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class VisualRequest:
    """Input payload for a visuals provider."""

    index: int
    description: str
    output_path: Path
    config: VisualConfig


@dataclass
class VisualResult:
    """Output from a visuals provider."""

    index: int
    image_path: Path


class VisualsProvider(ABC):
    """Interface all visuals providers must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g., 'placeholder', 'flux-fal')."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider can run (credentials present, deps installed)."""
        ...

    @abstractmethod
    def generate(self, request: VisualRequest) -> VisualResult:
        """Generate a single visual asset and write it to disk."""
        ...


# --- Registry ---

_PROVIDERS: dict[str, type[VisualsProvider]] = {}


def register_provider(name: str, cls: type[VisualsProvider]) -> None:
    """Register a visuals provider by name."""
    _PROVIDERS[name] = cls


def get_provider(name: str) -> VisualsProvider:
    """Instantiate a registered visuals provider."""
    if name not in _PROVIDERS:
        available = ", ".join(sorted(_PROVIDERS.keys())) or "(none)"
        raise ValueError(f"Unknown visuals provider '{name}'. Available: {available}")
    return _PROVIDERS[name]()


def _register_defaults() -> None:
    """Register built-in providers."""
    from src.pipeline.visuals.placeholder_provider import PlaceholderProvider
    register_provider("placeholder", PlaceholderProvider)

    from src.pipeline.visuals.stock_provider import PexelsStockProvider
    register_provider("pexels", PexelsStockProvider)


_register_defaults()


# --- Timing helper ---


_FALLBACK_CUE_SECONDS = 5.0


def assign_cue_timings(
    cues: list[dict],
    script: str,
    voiceover_timestamps: list[dict] | None,
) -> list[dict]:
    """Return a new cue list enriched with timestamp_start / timestamp_end.

    Correlates each cue's position in the script (by narration word count
    before the [VISUAL: ...] marker) with word-level voiceover timestamps.
    When voiceover timestamps are missing, falls back to a fixed 5-second
    slot per cue so the module stays runnable for visuals-only smoke tests.
    """
    if not cues:
        return []

    word_positions = _cue_word_positions(script)
    num_ts = len(voiceover_timestamps) if voiceover_timestamps else 0

    enriched: list[dict] = []
    for i, cue in enumerate(cues):
        if num_ts > 0 and i < len(word_positions):
            start_idx = min(word_positions[i], num_ts - 1)
            start = float(voiceover_timestamps[start_idx]["start"])

            if i + 1 < len(cues) and i + 1 < len(word_positions):
                end_idx = min(word_positions[i + 1], num_ts - 1)
                end = float(voiceover_timestamps[end_idx]["start"])
            else:
                end = float(voiceover_timestamps[num_ts - 1]["end"])
        else:
            start = i * _FALLBACK_CUE_SECONDS
            end = start + _FALLBACK_CUE_SECONDS

        # The first cue must cover the intro narration: otherwise the video
        # concat starts at cue[0].start and -shortest trims the audio tail.
        if i == 0:
            start = 0.0

        enriched.append(
            {
                "index": cue["index"],
                "description": cue["description"],
                "timestamp_start": start,
                "timestamp_end": end,
            }
        )

    return enriched


def _cue_word_positions(script: str) -> list[int]:
    """For each [VISUAL: ...] marker in the script, the narration word count
    that precedes it (i.e. the word index to look up in voiceover timestamps).
    """
    positions: list[int] = []
    word_count = 0
    last_end = 0
    for match in _VISUAL_CUE_RE.finditer(script):
        segment = script[last_end:match.start()]
        word_count += len(segment.split())
        positions.append(word_count)
        last_end = match.end()
    return positions
