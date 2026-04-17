"""Thumbnail provider abstraction — generates YouTube thumbnails."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ThumbnailConfig:
    """Render settings for thumbnail generation."""

    size: tuple[int, int] = (1280, 720)
    text_font: str = "Impact"
    text_color: str = "#FFFFFF"
    text_outline_color: str = "#000000"
    text_outline_width: int = 4
    brand_color: str = "#FF0000"
    background_style: str = "gradient"
    extra: dict = field(default_factory=dict)


@dataclass
class ThumbnailRequest:
    """Input payload for a thumbnail provider."""

    topic: str
    title_text: str
    output_path: Path
    config: ThumbnailConfig


@dataclass
class ThumbnailResult:
    """Output from a thumbnail provider."""

    thumbnail_path: Path


class ThumbnailProvider(ABC):
    """Interface all thumbnail providers must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g. 'pillow-only')."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider can run."""
        ...

    @abstractmethod
    def generate(self, request: ThumbnailRequest) -> ThumbnailResult:
        """Generate a thumbnail and write it to request.output_path."""
        ...


# --- Registry ---

_PROVIDERS: dict[str, type[ThumbnailProvider]] = {}


def register_provider(name: str, cls: type[ThumbnailProvider]) -> None:
    """Register a thumbnail provider by name."""
    _PROVIDERS[name] = cls


def get_provider(name: str) -> ThumbnailProvider:
    """Instantiate a registered thumbnail provider."""
    if name not in _PROVIDERS:
        available = ", ".join(sorted(_PROVIDERS.keys())) or "(none)"
        raise ValueError(f"Unknown thumbnail provider '{name}'. Available: {available}")
    return _PROVIDERS[name]()


def _register_defaults() -> None:
    """Register built-in providers."""
    from src.pipeline.thumbnail.pillow_provider import PillowThumbnailProvider
    register_provider("pillow-only", PillowThumbnailProvider)


_register_defaults()


def extract_title_text(topic: str, max_words: int = 5) -> str:
    """Extract short, punchy thumbnail text from a topic string.

    Takes the first few words and uppercases them for impact.
    """
    words = topic.strip().split()
    title = " ".join(words[:max_words])
    return title.upper()
