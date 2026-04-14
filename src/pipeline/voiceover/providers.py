"""TTS provider abstraction layer."""

from __future__ import annotations

import re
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


def estimate_word_timestamps(
    text: str,
    total_duration: float,
    start_offset: float = 0.0,
) -> list[WordTimestamp]:
    """Split a duration across words proportional to their character count.

    Used when a TTS provider gives coarse timing (per-sentence or per-clip)
    but not per-word. The result is an estimate — for frame-accurate timing,
    run a forced aligner like whisperx as a post-processing step.
    """
    words = text.split()
    if not words:
        return []

    char_counts = [len(re.sub(r"[^\w]", "", w)) or 1 for w in words]
    total_chars = sum(char_counts)

    timestamps: list[WordTimestamp] = []
    current = start_offset
    for word, chars in zip(words, char_counts):
        word_duration = (chars / total_chars) * total_duration
        timestamps.append(WordTimestamp(
            word=word,
            start=round(current, 3),
            end=round(current + word_duration, 3),
        ))
        current += word_duration

    return timestamps
