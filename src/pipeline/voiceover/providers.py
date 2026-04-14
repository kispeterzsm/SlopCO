"""TTS provider abstraction layer."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class WordTimestamp:
    """Single word with start/end timing."""

    word: str
    start: float
    end: float


@dataclass
class TTSResult:
    """Output from a TTS provider."""

    audio_path: Path
    timestamps: list[WordTimestamp]
    sample_rate: int
    duration: float


@dataclass
class VoiceConfig:
    """Voice configuration passed to providers."""

    voice_id: str = "default"
    speed: float = 1.0
    reference_audio: Path | None = None
    reference_text: str | None = None
    extra: dict = field(default_factory=dict)


class TTSProvider(ABC):
    """Interface all TTS providers must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g., 'f5-tts', 'edge-tts')."""
        ...

    @abstractmethod
    async def synthesize(self, text: str, voice: VoiceConfig, output_path: Path) -> TTSResult:
        """Generate speech audio from text.

        Args:
            text: Text to speak.
            voice: Voice configuration.
            output_path: Where to save the audio file.

        Returns:
            TTSResult with audio path, timestamps, and metadata.
        """
        ...

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if this provider can run (dependencies installed, GPU available, etc.)."""
        ...
