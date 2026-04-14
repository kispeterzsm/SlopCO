"""Tests for the voiceover pipeline module."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.core.config import ChannelConfig
from src.pipeline.base import PipelineContext
from src.pipeline.voiceover.module import (
    VoiceoverModule,
    strip_visual_cues,
    _parse_speed,
    register_provider,
    get_provider,
)
from src.pipeline.voiceover.providers import (
    TTSProvider,
    TTSResult,
    VoiceConfig,
    WordTimestamp,
    estimate_word_timestamps,
)


# --- Fixtures ---


def make_context(
    script: str | None = "Hello world.",
    tmp_path: Path | None = None,
    voiceover_provider: str = "edge-tts",
) -> PipelineContext:
    output = tmp_path or Path("/tmp/test-output")
    channel_config = ChannelConfig(
        channel_id="test-channel",
        channel_name="Test Channel",
        pipeline={
            "voiceover": voiceover_provider,
            "voiceover_config": {"voice": "en-US-GuyNeural", "speed": "+10%"},
        },
    )
    return PipelineContext(
        channel_id="test-channel",
        video_id="test-video-001",
        topic="Test Topic",
        keywords=["test"],
        output_dir=output,
        channel_config=channel_config,
        script=script,
    )


class FakeTTSProvider(TTSProvider):
    """Deterministic TTS provider for testing."""

    @property
    def name(self) -> str:
        return "fake-tts"

    async def is_available(self) -> bool:
        return True

    async def synthesize(self, text: str, voice: VoiceConfig, output_path: Path) -> TTSResult:
        audio_path = output_path.with_suffix(".wav")
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        audio_path.write_bytes(b"FAKE_AUDIO_DATA")

        words = text.split()
        timestamps = []
        t = 0.0
        for w in words:
            end = t + 0.3
            timestamps.append(WordTimestamp(word=w, start=round(t, 3), end=round(end, 3)))
            t = end

        return TTSResult(
            audio_path=audio_path,
            timestamps=timestamps,
            sample_rate=24000,
            duration=t,
        )


# --- Tests: strip_visual_cues ---


class TestStripVisualCues:
    def test_removes_visual_markers(self):
        script = "Hello [VISUAL: show mountain] world [VISUAL: transition fade] end."
        assert strip_visual_cues(script) == "Hello  world  end."

    def test_no_markers(self):
        assert strip_visual_cues("Just plain text.") == "Just plain text."

    def test_empty_string(self):
        assert strip_visual_cues("") == ""

    def test_only_markers(self):
        assert strip_visual_cues("[VISUAL: something]") == ""


# --- Tests: _parse_speed ---


class TestParseSpeed:
    def test_percentage_positive(self):
        assert _parse_speed("+10%") == 1.1

    def test_percentage_negative(self):
        assert _parse_speed("-20%") == 0.8

    def test_percentage_zero(self):
        assert _parse_speed("+0%") == 1.0

    def test_float_passthrough(self):
        assert _parse_speed(1.5) == 1.5

    def test_string_float(self):
        assert _parse_speed("1.2") == 1.2


# --- Tests: Provider registry ---


class TestProviderRegistry:
    def test_register_and_get(self):
        register_provider("fake-tts", FakeTTSProvider)
        provider = get_provider("fake-tts")
        assert provider.name == "fake-tts"

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown TTS provider"):
            get_provider("nonexistent-tts")


# --- Tests: VoiceoverModule ---


class TestVoiceoverModule:
    def test_validate_input_with_script(self):
        ctx = make_context(script="Some script text.")
        module = VoiceoverModule()
        assert module.validate_input(ctx) is True

    def test_validate_input_no_script(self):
        ctx = make_context(script=None)
        module = VoiceoverModule()
        assert module.validate_input(ctx) is False

    def test_validate_input_empty_script(self):
        ctx = make_context(script="   ")
        module = VoiceoverModule()
        assert module.validate_input(ctx) is False

    def test_module_name(self):
        module = VoiceoverModule()
        assert module.name == "voiceover"

    def test_execute_with_fake_provider(self, tmp_path: Path):
        ctx = make_context(script="Hello world.", tmp_path=tmp_path)
        provider = FakeTTSProvider()
        module = VoiceoverModule(provider=provider)

        result_ctx = module.execute(ctx)

        assert result_ctx.voiceover_path is not None
        assert result_ctx.voiceover_path.exists()
        assert result_ctx.voiceover_timestamps is not None
        assert len(result_ctx.voiceover_timestamps) == 2
        assert result_ctx.voiceover_timestamps[0]["word"] == "Hello"
        assert result_ctx.voiceover_timestamps[1]["word"] == "world."

    def test_execute_strips_visual_cues(self, tmp_path: Path):
        script = "Hello [VISUAL: show image] world."
        ctx = make_context(script=script, tmp_path=tmp_path)
        provider = FakeTTSProvider()
        module = VoiceoverModule(provider=provider)

        result_ctx = module.execute(ctx)

        # "Hello  world." after stripping — 2 words synthesized
        assert result_ctx.voiceover_timestamps is not None
        words = [t["word"] for t in result_ctx.voiceover_timestamps]
        assert "Hello" in words
        assert "world." in words


# --- Tests: WordTimestamp ---


class TestWordTimestamp:
    def test_fields(self):
        ts = WordTimestamp(word="hello", start=0.0, end=0.5)
        assert ts.word == "hello"
        assert ts.start == 0.0
        assert ts.end == 0.5


class TestEstimateWordTimestamps:
    def test_splits_duration_across_words(self):
        # "one two three" — 3/3/5 chars → 3/11, 3/11, 5/11 of 11.0s
        result = estimate_word_timestamps("one two three", total_duration=11.0)
        assert len(result) == 3
        assert result[0].word == "one"
        assert result[0].start == 0.0
        assert result[0].end == 3.0
        assert result[1].start == 3.0
        assert result[1].end == 6.0
        assert result[2].start == 6.0
        assert result[2].end == 11.0

    def test_applies_start_offset(self):
        result = estimate_word_timestamps("a b", total_duration=2.0, start_offset=5.0)
        assert result[0].start == 5.0
        assert result[-1].end == 7.0

    def test_empty_text(self):
        assert estimate_word_timestamps("", total_duration=1.0) == []

    def test_strips_punctuation_for_char_count(self):
        # "hi, world!" — 2 and 5 chars (punctuation stripped) — total 7
        result = estimate_word_timestamps("hi, world!", total_duration=7.0)
        assert len(result) == 2
        assert result[0].word == "hi,"
        assert abs(result[0].end - 2.0) < 1e-6
        assert result[1].word == "world!"
        assert abs(result[1].end - 7.0) < 1e-6


# --- Tests: SLURM integration ---


class TestSlurmScript:
    def test_generate_script(self):
        from src.integrations.slurm import generate_slurm_script, SlurmConfig

        script = generate_slurm_script(
            input_text_path=Path("/data/input.txt"),
            output_audio_path=Path("/data/output.wav"),
            output_timestamps_path=Path("/data/timestamps.json"),
            voice_config_json='{"voice_id": "default"}',
            config=SlurmConfig(partition="gpu", container_path="/containers/f5tts.sif"),
        )

        assert "#SBATCH --partition=gpu" in script
        assert "#SBATCH --gres=gpu:1" in script
        assert "singularity exec --nv" in script
        assert "/containers/f5tts.sif" in script
        assert "F5TTSProvider" in script
