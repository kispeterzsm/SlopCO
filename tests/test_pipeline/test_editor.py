"""Tests for the editor pipeline module."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from src.core.config import ChannelConfig
from src.pipeline.base import PipelineContext
from src.pipeline.editor.module import EditorModule
from src.pipeline.editor.providers import (
    EditorConfig,
    EditorProvider,
    EditorRequest,
    EditorResult,
    _PROVIDERS,
    get_provider,
    register_provider,
)
from src.pipeline.editor.subtitles import build_srt, format_srt_timestamp


# --- Fixtures ---


def make_context(
    tmp_path: Path,
    *,
    voiceover_path: Path | None = None,
    voiceover_timestamps: list[dict] | None = None,
    visual_paths: list[Path] | None = None,
    visual_cues: list[dict] | None = None,
    editor_provider: str | None = "ffmpeg-default",
    editor_config: dict | None = None,
) -> PipelineContext:
    channel_config = ChannelConfig(
        channel_id="test-channel",
        channel_name="Test Channel",
        pipeline={
            "scriptwriter": "claude",
            "voiceover": "edge-tts",
            "visuals": "placeholder",
            "editor": editor_provider,
            "editor_config": editor_config
            or {
                "resolution": "320x180",
                "fps": 30,
                "subtitle_style": "plain white, bottom-center",
            },
        },
    )
    ctx = PipelineContext(
        channel_id="test-channel",
        video_id="test-video-001",
        topic="Test",
        keywords=["test"],
        output_dir=tmp_path,
        channel_config=channel_config,
    )
    ctx.voiceover_path = voiceover_path
    ctx.voiceover_timestamps = voiceover_timestamps
    ctx.visual_paths = visual_paths
    ctx.visual_cues = visual_cues
    return ctx


class FakeEditorProvider(EditorProvider):
    """Deterministic editor provider that writes a tiny stub file."""

    def __init__(self, *, available: bool = True) -> None:
        self._available = available
        self.requests: list[EditorRequest] = []

    @property
    def name(self) -> str:
        return "fake-editor"

    def is_available(self) -> bool:
        return self._available

    def render(self, request: EditorRequest) -> EditorResult:
        self.requests.append(request)
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        request.output_path.write_bytes(b"FAKE_MP4_BYTES")
        return EditorResult(video_path=request.output_path, duration=12.5)


# --- Tests: build_srt / format_srt_timestamp ---


class TestFormatSrtTimestamp:
    def test_zero(self):
        assert format_srt_timestamp(0.0) == "00:00:00,000"

    def test_sub_second(self):
        assert format_srt_timestamp(0.5) == "00:00:00,500"

    def test_fractional_millis_rounds(self):
        assert format_srt_timestamp(0.1234) == "00:00:00,123"

    def test_hours_minutes_seconds(self):
        assert format_srt_timestamp(3661.5) == "01:01:01,500"

    def test_negative_clamped_to_zero(self):
        assert format_srt_timestamp(-1.0) == "00:00:00,000"


class TestBuildSrt:
    def test_empty_returns_empty_string(self):
        assert build_srt([]) == ""

    def test_single_word(self):
        srt = build_srt([{"word": "hello", "start": 0.5, "end": 1.0}])
        assert "1\n" in srt
        assert "00:00:00,500 --> 00:00:01,000" in srt
        assert "hello" in srt

    def test_multiple_chunks(self):
        words = [
            {"word": f"w{i}", "start": float(i), "end": float(i) + 0.5}
            for i in range(5)
        ]
        srt = build_srt(words, words_per_cue=2)
        # 5 words @ 2 per cue → 3 blocks (2+2+1)
        assert srt.count("-->") == 3
        assert "w0 w1" in srt
        assert "w2 w3" in srt
        assert "w4" in srt

    def test_chunk_uses_first_start_and_last_end(self):
        words = [
            {"word": "a", "start": 1.0, "end": 1.5},
            {"word": "b", "start": 1.5, "end": 2.0},
            {"word": "c", "start": 2.0, "end": 2.5},
        ]
        srt = build_srt(words, words_per_cue=3)
        assert "00:00:01,000 --> 00:00:02,500" in srt
        assert "a b c" in srt

    def test_invalid_words_per_cue_raises(self):
        with pytest.raises(ValueError):
            build_srt([{"word": "x", "start": 0, "end": 1}], words_per_cue=0)


# --- Tests: provider registry ---


class TestProviderRegistry:
    def test_register_and_get_roundtrip(self):
        register_provider("fake-editor", FakeEditorProvider)
        try:
            provider = get_provider("fake-editor")
            assert isinstance(provider, FakeEditorProvider)
        finally:
            _PROVIDERS.pop("fake-editor", None)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown editor provider"):
            get_provider("does-not-exist")

    def test_ffmpeg_default_registered_by_default(self):
        assert "ffmpeg-default" in _PROVIDERS


# --- Tests: EditorModule ---


class TestEditorModule:
    def test_name(self):
        assert EditorModule().name == "editor"

    def test_validate_input_requires_all_fields(self, tmp_path):
        voice = tmp_path / "voice.mp3"
        voice.write_bytes(b"x")
        img = tmp_path / "img.png"
        img.write_bytes(b"x")
        cues = [{"index": 0, "description": "a", "timestamp_start": 0, "timestamp_end": 1}]

        # missing voiceover
        ctx = make_context(tmp_path, visual_paths=[img], visual_cues=cues)
        assert EditorModule().validate_input(ctx) is False

        # missing visual_paths
        ctx = make_context(tmp_path, voiceover_path=voice, visual_cues=cues)
        assert EditorModule().validate_input(ctx) is False

        # missing visual_cues
        ctx = make_context(tmp_path, voiceover_path=voice, visual_paths=[img])
        assert EditorModule().validate_input(ctx) is False

        # all present
        ctx = make_context(
            tmp_path,
            voiceover_path=voice,
            visual_paths=[img],
            visual_cues=cues,
        )
        assert EditorModule().validate_input(ctx) is True

    def test_execute_calls_provider_and_sets_final_path(self, tmp_path):
        voice = tmp_path / "voice.mp3"
        voice.write_bytes(b"x")
        img = tmp_path / "img.png"
        img.write_bytes(b"x")
        cues = [
            {"index": 0, "description": "a", "timestamp_start": 0.0, "timestamp_end": 1.0}
        ]
        timestamps = [{"word": "hi", "start": 0.0, "end": 1.0}]

        ctx = make_context(
            tmp_path,
            voiceover_path=voice,
            voiceover_timestamps=timestamps,
            visual_paths=[img],
            visual_cues=cues,
        )
        provider = FakeEditorProvider()
        module = EditorModule(provider=provider)
        result = module.execute(ctx)

        assert len(provider.requests) == 1
        req = provider.requests[0]
        assert req.visual_paths == [img]
        assert req.voiceover_path == voice
        assert req.voiceover_timestamps == timestamps
        assert req.work_dir == tmp_path / "test-video-001" / "editor"
        assert req.output_path == tmp_path / "test-video-001" / "editor" / "final.mp4"

        assert result.final_video_path == req.output_path
        assert result.final_video_path.exists()

    def test_execute_raises_when_provider_unavailable(self, tmp_path):
        voice = tmp_path / "voice.mp3"
        voice.write_bytes(b"x")
        img = tmp_path / "img.png"
        img.write_bytes(b"x")
        cues = [{"index": 0, "description": "a", "timestamp_start": 0, "timestamp_end": 1}]

        ctx = make_context(
            tmp_path,
            voiceover_path=voice,
            visual_paths=[img],
            visual_cues=cues,
        )
        provider = FakeEditorProvider(available=False)
        module = EditorModule(provider=provider)
        with pytest.raises(RuntimeError, match="not available"):
            module.execute(ctx)

    def test_build_editor_config_parses_resolution_and_fps(self, tmp_path):
        ctx = make_context(
            tmp_path,
            editor_config={
                "resolution": "1920x1080",
                "fps": 24,
                "ken_burns": False,
                "subtitle_style": "yellow top",
            },
        )
        module = EditorModule()
        cfg = module._build_editor_config(ctx)
        assert cfg.resolution == (1920, 1080)
        assert cfg.fps == 24
        assert cfg.ken_burns is False
        assert cfg.subtitle_style == "yellow top"


# --- Tests: FFmpegDefaultProvider arg building ---


def _get_ffmpeg_provider():
    from src.pipeline.editor.ffmpeg_provider import FFmpegDefaultProvider
    return FFmpegDefaultProvider


class TestFFmpegArgBuilding:
    def _make_request(
        self,
        tmp_path: Path,
        *,
        num_visuals: int = 2,
        cue_durations: list[float] | None = None,
        voiceover_timestamps: list[dict] | None = None,
        ken_burns: bool = True,
    ) -> EditorRequest:
        work_dir = tmp_path / "editor"
        work_dir.mkdir(parents=True, exist_ok=True)
        visual_paths = []
        visual_cues = []
        durations = cue_durations or [1.0] * num_visuals
        running = 0.0
        for i in range(num_visuals):
            p = tmp_path / f"img_{i}.png"
            p.write_bytes(b"x")
            visual_paths.append(p)
            visual_cues.append(
                {
                    "index": i,
                    "description": f"cue {i}",
                    "timestamp_start": running,
                    "timestamp_end": running + durations[i],
                }
            )
            running += durations[i]
        voice = tmp_path / "voice.mp3"
        voice.write_bytes(b"x")
        return EditorRequest(
            visual_paths=visual_paths,
            visual_cues=visual_cues,
            voiceover_path=voice,
            voiceover_timestamps=voiceover_timestamps or [],
            output_path=work_dir / "final.mp4",
            work_dir=work_dir,
            config=EditorConfig(
                resolution=(640, 360),
                fps=30,
                ken_burns=ken_burns,
            ),
        )

    def test_filter_graph_has_per_visual_chain_and_concat(self, tmp_path):
        provider = _get_ffmpeg_provider()()
        req = self._make_request(tmp_path, num_visuals=2)
        graph = provider._build_filter_graph(
            num_visuals=2,
            durations=[1.0, 2.0],
            width=640,
            height=360,
            fps=30,
            ken_burns=True,
            srt_rel=None,
        )
        assert "[0:v]" in graph
        assert "[1:v]" in graph
        assert "[v0]" in graph
        assert "[v1]" in graph
        assert "concat=n=2:v=1:a=0[vc]" in graph
        assert "640" in graph and "360" in graph
        assert "fps=30" in graph
        assert "zoompan" in graph
        assert "[vc]null[vout]" in graph  # no SRT → null passthrough

    def test_filter_graph_without_ken_burns_has_no_zoompan(self, tmp_path):
        provider = _get_ffmpeg_provider()()
        graph = provider._build_filter_graph(
            num_visuals=1,
            durations=[1.0],
            width=640,
            height=360,
            fps=30,
            ken_burns=False,
            srt_rel=None,
        )
        assert "zoompan" not in graph

    def test_filter_graph_with_srt_uses_subtitles_filter(self, tmp_path):
        provider = _get_ffmpeg_provider()()
        graph = provider._build_filter_graph(
            num_visuals=1,
            durations=[1.0],
            width=640,
            height=360,
            fps=30,
            ken_burns=True,
            srt_rel="subs.srt",
        )
        assert "[vc]subtitles=subs.srt" in graph
        assert "[vout]" in graph
        assert "null" not in graph.split("[vc]")[-1]

    def test_zero_duration_cue_clamped(self, tmp_path):
        provider = _get_ffmpeg_provider()()
        req = self._make_request(tmp_path, num_visuals=1, cue_durations=[0.0])
        durations = provider._cue_durations(req, fps=30)
        assert durations[0] > 0
        assert durations[0] == pytest.approx(1 / 30)

    def test_argv_has_audio_input_after_visuals(self, tmp_path):
        provider = _get_ffmpeg_provider()()
        req = self._make_request(tmp_path, num_visuals=3)
        argv = provider._build_ffmpeg_args(req, srt_rel=None)

        # Find all -i occurrences
        i_positions = [idx for idx, a in enumerate(argv) if a == "-i"]
        assert len(i_positions) == 4  # 3 visuals + 1 audio
        # audio is the last -i
        audio_input_path = argv[i_positions[-1] + 1]
        assert audio_input_path == str(req.voiceover_path)

        # -map uses index 3 for audio (0,1,2 are visuals)
        assert "3:a" in argv

    def test_argv_contains_output_path_last(self, tmp_path):
        provider = _get_ffmpeg_provider()()
        req = self._make_request(tmp_path, num_visuals=1)
        argv = provider._build_ffmpeg_args(req, srt_rel=None)
        assert argv[-1] == str(req.output_path)
        assert "-shortest" in argv
        assert "yuv420p" in argv

    def test_argv_uses_configured_codecs(self, tmp_path):
        provider = _get_ffmpeg_provider()()
        req = self._make_request(tmp_path, num_visuals=1)
        req.config.video_codec = "libx264"
        req.config.audio_codec = "aac"
        req.config.audio_bitrate = "128k"
        argv = provider._build_ffmpeg_args(req, srt_rel=None)
        assert "libx264" in argv
        assert "aac" in argv
        assert "128k" in argv


# --- Integration test (requires real ffmpeg binary) ---


_FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None


@pytest.mark.skipif(not _FFMPEG_AVAILABLE, reason="ffmpeg binary not installed")
class TestFFmpegIntegration:
    def test_render_produces_mp4(self, tmp_path):
        pytest.importorskip("PIL")
        pytest.importorskip("soundfile")
        pytest.importorskip("numpy")

        from PIL import Image
        import numpy as np
        import soundfile as sf

        work_dir = tmp_path / "editor"
        work_dir.mkdir()

        img1 = tmp_path / "img_0.png"
        img2 = tmp_path / "img_1.png"
        Image.new("RGB", (32, 32), color=(255, 0, 0)).save(img1)
        Image.new("RGB", (32, 32), color=(0, 255, 0)).save(img2)

        voice = tmp_path / "voice.wav"
        sr = 16000
        sf.write(str(voice), np.zeros(sr, dtype=np.float32), sr)

        req = EditorRequest(
            visual_paths=[img1, img2],
            visual_cues=[
                {"index": 0, "description": "a", "timestamp_start": 0.0, "timestamp_end": 0.5},
                {"index": 1, "description": "b", "timestamp_start": 0.5, "timestamp_end": 1.0},
            ],
            voiceover_path=voice,
            voiceover_timestamps=[],
            output_path=work_dir / "final.mp4",
            work_dir=work_dir,
            config=EditorConfig(resolution=(160, 120), fps=15),
        )

        provider = _get_ffmpeg_provider()()
        assert provider.is_available()
        result = provider.render(req)
        assert result.video_path.exists()
        assert result.video_path.stat().st_size > 0
