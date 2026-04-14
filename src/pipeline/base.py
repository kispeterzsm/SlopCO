"""Pipeline base classes — PipelineContext and PipelineModule."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from src.core.config import ChannelConfig


@dataclass
class PipelineContext:
    """Shared state flowing through all pipeline modules."""

    channel_id: str
    video_id: str
    topic: str
    keywords: list[str]
    output_dir: Path
    channel_config: ChannelConfig

    script: str | None = None
    voiceover_path: Path | None = None
    voiceover_timestamps: list[dict] | None = None
    visual_cues: list[dict] | None = None
    visual_paths: list[Path] | None = None
    music_path: Path | None = None
    final_video_path: Path | None = None
    thumbnail_path: Path | None = None
    metadata: dict = field(default_factory=dict)


class PipelineModule(ABC):
    """Base class for all pipeline modules."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Module name for logging and registry."""
        ...

    @abstractmethod
    def validate_input(self, context: PipelineContext) -> bool:
        """Check if this module can run with the given context."""
        ...

    @abstractmethod
    def execute(self, context: PipelineContext) -> PipelineContext:
        """Process the context and return updated context."""
        ...
