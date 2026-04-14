"""Voiceover pipeline module — converts script text to speech audio."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.voiceover.providers import TTSProvider, TTSResult, VoiceConfig

logger = logging.getLogger(__name__)

# Provider registry — maps config names to classes
_PROVIDERS: dict[str, type[TTSProvider]] = {}


def register_provider(name: str, cls: type[TTSProvider]) -> None:
    """Register a TTS provider by name."""
    _PROVIDERS[name] = cls


def get_provider(name: str) -> TTSProvider:
    """Instantiate a registered TTS provider."""
    if name not in _PROVIDERS:
        available = ", ".join(_PROVIDERS.keys())
        raise ValueError(f"Unknown TTS provider '{name}'. Available: {available}")
    return _PROVIDERS[name]()


def _register_defaults() -> None:
    """Register built-in providers."""
    from src.pipeline.voiceover.edge_tts_provider import EdgeTTSProvider
    register_provider("edge-tts", EdgeTTSProvider)

    try:
        from src.pipeline.voiceover.f5_tts import F5TTSProvider
        register_provider("f5-tts", F5TTSProvider)
    except ImportError:
        logger.debug("F5-TTS not available (missing dependencies)")


_register_defaults()


class VoiceoverModule(PipelineModule):
    """Pipeline module that converts script text to voiceover audio.

    Reads the script from PipelineContext, strips visual cue markers,
    synthesizes speech via the configured TTS provider, and writes
    the audio path + word-level timestamps back to the context.
    """

    def __init__(self, provider: TTSProvider | None = None) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "voiceover"

    def validate_input(self, context: PipelineContext) -> bool:
        """Script must exist in context."""
        return context.script is not None and len(context.script.strip()) > 0

    def execute(self, context: PipelineContext) -> PipelineContext:
        """Synthesize voiceover and attach to context."""
        return asyncio.run(self._execute_async(context))

    async def _execute_async(self, context: PipelineContext) -> PipelineContext:
        provider = self._resolve_provider(context)
        voice = self._build_voice_config(context)
        narration_text = strip_visual_cues(context.script or "")

        if not narration_text.strip():
            raise ValueError("Script has no narration text after stripping visual cues")

        output_path = context.output_dir / context.video_id / "voiceover"

        logger.info("Running voiceover with provider '%s'", provider.name)

        if not await provider.is_available():
            raise RuntimeError(
                f"TTS provider '{provider.name}' is not available. "
                "Check dependencies and GPU availability."
            )

        result: TTSResult = await provider.synthesize(narration_text, voice, output_path)

        context.voiceover_path = result.audio_path
        context.voiceover_timestamps = [
            {"word": ts.word, "start": ts.start, "end": ts.end}
            for ts in result.timestamps
        ]

        logger.info(
            "Voiceover complete: %s (%.1fs, %d words)",
            result.audio_path,
            result.duration,
            len(result.timestamps),
        )
        return context

    def _resolve_provider(self, context: PipelineContext) -> TTSProvider:
        """Get provider from explicit init, or from channel config."""
        if self._provider is not None:
            return self._provider

        provider_name = context.channel_config.get("pipeline", {}).get("voiceover", "edge-tts")
        return get_provider(provider_name)

    def _build_voice_config(self, context: PipelineContext) -> VoiceConfig:
        """Build VoiceConfig from channel config."""
        vo_config = context.channel_config.get("pipeline", {}).get("voiceover_config", {})

        voice_id = vo_config.get("voice", "default")
        speed = _parse_speed(vo_config.get("speed", "1.0"))

        ref_audio = vo_config.get("reference_audio")
        ref_text = vo_config.get("reference_text")

        return VoiceConfig(
            voice_id=voice_id,
            speed=speed,
            reference_audio=Path(ref_audio) if ref_audio else None,
            reference_text=ref_text,
            extra=vo_config,
        )


def strip_visual_cues(script: str) -> str:
    """Remove [VISUAL: ...] markers from script text."""
    return re.sub(r"\[VISUAL:\s*[^\]]*\]", "", script).strip()


def _parse_speed(speed_val: str | float) -> float:
    """Parse speed from config (handles '+10%' format or float)."""
    if isinstance(speed_val, (int, float)):
        return float(speed_val)
    speed_str = str(speed_val).strip()
    match = re.match(r"([+-]?\d+)%", speed_str)
    if match:
        return 1.0 + int(match.group(1)) / 100.0
    return float(speed_str)
