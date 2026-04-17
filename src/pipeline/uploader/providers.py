"""Uploader provider abstraction — publishes videos to platforms."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class UploaderConfig:
    """Upload settings for a video."""

    privacy: str = "private"
    category: str = "22"  # People & Blogs
    default_language: str = "en"
    schedule_offset_hours: int = 0  # 0 = publish immediately
    notify_subscribers: bool = True
    youtube_refresh_token_env: str = "YOUTUBE_REFRESH_TOKEN"
    extra: dict = field(default_factory=dict)


@dataclass
class UploadRequest:
    """Input payload for an uploader provider."""

    video_path: Path
    thumbnail_path: Path | None
    title: str
    description: str
    tags: list[str]
    category: str
    privacy: str
    config: UploaderConfig


@dataclass
class UploadResult:
    """Output from an uploader provider."""

    youtube_id: str
    youtube_url: str


class UploaderProvider(ABC):
    """Interface all uploader providers must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g. 'youtube-api')."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider can run (credentials present, deps installed)."""
        ...

    @abstractmethod
    def upload(self, request: UploadRequest) -> UploadResult:
        """Upload the video and return the result."""
        ...


# --- Registry ---

_PROVIDERS: dict[str, type[UploaderProvider]] = {}


def register_provider(name: str, cls: type[UploaderProvider]) -> None:
    """Register an uploader provider by name."""
    _PROVIDERS[name] = cls


def get_provider(name: str) -> UploaderProvider:
    """Instantiate a registered uploader provider."""
    if name not in _PROVIDERS:
        available = ", ".join(sorted(_PROVIDERS.keys())) or "(none)"
        raise ValueError(f"Unknown uploader provider '{name}'. Available: {available}")
    return _PROVIDERS[name]()


def _register_defaults() -> None:
    """Register built-in providers."""
    from src.pipeline.uploader.youtube_provider import YouTubeAPIProvider
    register_provider("youtube-api", YouTubeAPIProvider)


_register_defaults()
