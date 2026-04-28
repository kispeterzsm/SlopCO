"""Editor provider abstraction — turns voiceover + visuals (or clips) into a final MP4."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.pipeline.clips.providers import ClipAsset


@dataclass
class EditorConfig:
    """Render settings for the final video."""

    resolution: tuple[int, int] = (1280, 720)
    fps: int = 30
    subtitle_style: str = ""
    ken_burns: bool = True
    video_codec: str = "libx264"
    audio_codec: str = "aac"
    audio_bitrate: str = "192k"
    crf: int = 23
    preset: str = "medium"
    extra: dict = field(default_factory=dict)


@dataclass
class EditorRequest:
    """Input payload for an editor provider.

    Two render modes supported:
      - Narrated (visual_paths + voiceover_path): the default ffmpeg-default flow.
      - Compilation (clips, optional music_path, no voiceover): the
        compilation-ffmpeg flow used by clip-compilation channels.
    """

    visual_paths: list[Path]
    visual_cues: list[dict]
    voiceover_path: Path | None
    voiceover_timestamps: list[dict]
    output_path: Path
    work_dir: Path
    config: EditorConfig
    clips: list[ClipAsset] | None = None
    music_path: Path | None = None


@dataclass
class EditorResult:
    """Output from an editor provider."""

    video_path: Path
    duration: float


class EditorProvider(ABC):
    """Interface all editor providers must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g. 'ffmpeg-default')."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider can run (binary present, deps installed)."""
        ...

    @abstractmethod
    def render(self, request: EditorRequest) -> EditorResult:
        """Render the final video and write it to request.output_path."""
        ...


# --- Registry ---

_PROVIDERS: dict[str, type[EditorProvider]] = {}


def register_provider(name: str, cls: type[EditorProvider]) -> None:
    """Register an editor provider by name."""
    _PROVIDERS[name] = cls


def get_provider(name: str) -> EditorProvider:
    """Instantiate a registered editor provider."""
    if name not in _PROVIDERS:
        available = ", ".join(sorted(_PROVIDERS.keys())) or "(none)"
        raise ValueError(f"Unknown editor provider '{name}'. Available: {available}")
    return _PROVIDERS[name]()


def _register_defaults() -> None:
    """Register built-in providers.

    `compilation-ffmpeg` self-registers at the bottom of its own module to
    avoid a circular import (it imports EditorRequest from this file at
    load time, so we cannot import it back here at module-load time).
    Production callers go through `editor.module`, which side-effect-imports
    `compilation_provider` to trigger that self-registration.
    """
    from src.pipeline.editor.ffmpeg_provider import FFmpegDefaultProvider

    register_provider("ffmpeg-default", FFmpegDefaultProvider)


_register_defaults()
