"""edge-tts provider — free Microsoft Edge TTS for development and fallback."""

from __future__ import annotations

import logging
from pathlib import Path

from src.pipeline.voiceover.providers import (
    TTSProvider,
    TTSResult,
    VoiceConfig,
    WordTimestamp,
    estimate_word_timestamps,
)

logger = logging.getLogger(__name__)

# Sensible defaults for narration voices
DEFAULT_VOICES = {
    "en": "en-US-GuyNeural",
    "en-female": "en-US-JennyNeural",
}


class EdgeTTSProvider(TTSProvider):
    """Free TTS via Microsoft Edge's speech service.

    No API key needed. Good quality for development and testing.
    No GPU required — runs on CPU, synthesizes server-side.
    """

    @property
    def name(self) -> str:
        return "edge-tts"

    async def is_available(self) -> bool:
        try:
            import edge_tts  # noqa: F401
            return True
        except ImportError:
            return False

    async def synthesize(self, text: str, voice: VoiceConfig, output_path: Path) -> TTSResult:
        """Generate speech using edge-tts.

        Produces MP3 audio with word-level timestamps parsed from
        the WordBoundary events that edge-tts provides.
        """
        import edge_tts

        output_path = output_path.with_suffix(".mp3")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        voice_id = voice.voice_id
        if voice_id == "default":
            voice_id = DEFAULT_VOICES["en"]

        speed_str = _speed_to_edge_rate(voice.speed)

        logger.info("Synthesizing %d chars with edge-tts (voice=%s)...", len(text), voice_id)

        communicate = edge_tts.Communicate(text, voice_id, rate=speed_str)

        timestamps: list[WordTimestamp] = []
        audio_chunks: list[bytes] = []

        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])
            elif chunk["type"] == "SentenceBoundary":
                start_s = chunk["offset"] / 1e7
                duration_s = chunk["duration"] / 1e7
                timestamps.extend(estimate_word_timestamps(
                    chunk["text"],
                    total_duration=duration_s,
                    start_offset=start_s,
                ))
            elif chunk["type"] == "WordBoundary":
                start_s = chunk["offset"] / 1e7
                end_s = start_s + chunk["duration"] / 1e7
                timestamps.append(WordTimestamp(
                    word=chunk["text"],
                    start=round(start_s, 3),
                    end=round(end_s, 3),
                ))

        with open(output_path, "wb") as f:
            for chunk in audio_chunks:
                f.write(chunk)

        duration = timestamps[-1].end if timestamps else 0.0

        logger.info("edge-tts synthesis complete: %.1fs audio", duration)

        return TTSResult(
            audio_path=output_path,
            timestamps=timestamps,
            sample_rate=24000,
            duration=duration,
        )


def _speed_to_edge_rate(speed: float) -> str:
    """Convert speed multiplier (1.0 = normal) to edge-tts rate string."""
    if speed == 1.0:
        return "+0%"
    pct = int((speed - 1.0) * 100)
    return f"{pct:+d}%"
