"""F5-TTS provider — state-of-the-art open-source TTS.

F5-TTS uses flow matching for high-quality, natural-sounding speech synthesis.
Supports zero-shot voice cloning from a short reference audio clip.
Requires GPU (runs on AAU AI-LAB cluster via SLURM for production).

GitHub: https://github.com/SWivid/F5-TTS
License: MIT
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from src.pipeline.voiceover.providers import TTSProvider, TTSResult, VoiceConfig, WordTimestamp

logger = logging.getLogger(__name__)


class F5TTSProvider(TTSProvider):
    """F5-TTS: Flow-matching based text-to-speech.

    State of the art in open-source TTS as of 2025. Produces near-human
    quality speech with natural prosody. Supports voice cloning from
    a ~10s reference audio clip.
    """

    def __init__(self, model_name: str = "F5-TTS", device: str | None = None) -> None:
        self._model_name = model_name
        self._device = device
        self._api: object | None = None

    @property
    def name(self) -> str:
        return "f5-tts"

    async def is_available(self) -> bool:
        """Check if F5-TTS and torch with CUDA are available."""
        try:
            import torch  # noqa: F401
            import f5_tts  # noqa: F401

            if self._device is None:
                return torch.cuda.is_available()
            return True
        except ImportError:
            return False

    def _load_model(self) -> None:
        """Lazy-load F5-TTS model on first use."""
        if self._api is not None:
            return

        from f5_tts.api import F5TTS

        logger.info("Loading F5-TTS model '%s'...", self._model_name)
        kwargs = {}
        if self._device:
            kwargs["device"] = self._device
        self._api = F5TTS(model_type=self._model_name, **kwargs)
        logger.info("F5-TTS model loaded.")

    async def synthesize(self, text: str, voice: VoiceConfig, output_path: Path) -> TTSResult:
        """Generate speech using F5-TTS.

        Args:
            text: Text to synthesize.
            voice: Must include reference_audio for voice cloning.
                   reference_text is optional (auto-transcribed if omitted).
            output_path: Where to save the WAV file.
        """
        self._load_model()

        from f5_tts.api import F5TTS
        import soundfile as sf

        api: F5TTS = self._api  # type: ignore[assignment]
        output_path = output_path.with_suffix(".wav")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        ref_audio = str(voice.reference_audio) if voice.reference_audio else ""
        ref_text = voice.reference_text or ""

        speed = voice.speed if voice.speed != 1.0 else voice.extra.get("speed", 1.0)

        logger.info("Synthesizing %d chars with F5-TTS...", len(text))

        wav, sample_rate, _ = api.infer(
            ref_file=ref_audio,
            ref_text=ref_text,
            gen_text=text,
            file_wave=str(output_path),
            speed=speed,
        )

        info = sf.info(str(output_path))
        duration = info.duration

        timestamps = _estimate_timestamps(text, duration)

        logger.info("F5-TTS synthesis complete: %.1fs audio at %dHz", duration, sample_rate)

        return TTSResult(
            audio_path=output_path,
            timestamps=timestamps,
            sample_rate=sample_rate,
            duration=duration,
        )


def _estimate_timestamps(text: str, total_duration: float) -> list[WordTimestamp]:
    """Estimate word-level timestamps proportional to word length.

    F5-TTS does not natively output word-level timestamps, so we estimate
    based on character count. For precise timestamps, run a forced alignment
    tool (e.g., whisperx) as a post-processing step.
    """
    words = text.split()
    if not words:
        return []

    char_counts = [len(re.sub(r"[^\w]", "", w)) or 1 for w in words]
    total_chars = sum(char_counts)

    timestamps = []
    current_time = 0.0
    for word, chars in zip(words, char_counts):
        word_duration = (chars / total_chars) * total_duration
        timestamps.append(WordTimestamp(
            word=word,
            start=round(current_time, 3),
            end=round(current_time + word_duration, 3),
        ))
        current_time += word_duration

    return timestamps
