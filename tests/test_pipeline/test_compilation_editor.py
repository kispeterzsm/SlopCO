"""Tests for the compilation-ffmpeg editor provider — filter graph + argv."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from src.pipeline.clips.providers import ClipAsset
from src.pipeline.editor.compilation_provider import CompilationFFmpegProvider
from src.pipeline.editor.providers import (
    _PROVIDERS,
    EditorConfig,
    EditorRequest,
)


def _make_clip(tmp_path: Path, name: str, duration: float, has_audio: bool = True) -> ClipAsset:
    p = tmp_path / name
    p.write_bytes(b"FAKE_MP4")
    return ClipAsset(
        path=p,
        duration_s=duration,
        source_url=f"https://example.com/{name}",
        source_title=f"Title {name}",
        creator="creator",
        platform="youtube",
        license=None,
        attribution_required=True,
        width=1280,
        height=720,
        has_audio=has_audio,
    )


def _make_request(
    tmp_path: Path,
    *,
    num_clips: int = 3,
    music_path: Path | None = None,
    has_audio_per_clip: list[bool] | None = None,
    extra_config: dict | None = None,
) -> EditorRequest:
    work = tmp_path / "editor"
    work.mkdir(parents=True, exist_ok=True)
    has_audio_per_clip = has_audio_per_clip or [True] * num_clips
    clips = [
        _make_clip(tmp_path, f"clip_{i}.mp4", duration=10.0, has_audio=has_audio_per_clip[i])
        for i in range(num_clips)
    ]
    cfg = EditorConfig(
        resolution=(640, 360),
        fps=30,
        extra=extra_config or {"audio_normalize": True},
    )
    return EditorRequest(
        visual_paths=[],
        visual_cues=[],
        voiceover_path=None,
        voiceover_timestamps=[],
        output_path=work / "final.mp4",
        work_dir=work,
        config=cfg,
        clips=clips,
        music_path=music_path,
    )


class TestProviderRegistration:
    def test_compilation_ffmpeg_registered(self):
        assert "compilation-ffmpeg" in _PROVIDERS


class TestFilterGraph:
    def test_hard_cut_no_music(self, tmp_path):
        provider = CompilationFFmpegProvider()
        req = _make_request(tmp_path, num_clips=3)
        graph = provider._build_filter_graph(req)

        # Per-clip video chains
        for i in range(3):
            assert f"[{i}:v]scale=640:360:force_original_aspect_ratio=decrease" in graph
            assert f"[v{i}]" in graph
            assert f"[{i}:a]aresample=async=1:first_pts=0" in graph
            assert f"[a{i}]" in graph

        # Concat
        assert "[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[vc][acraw]" in graph

        # Loudnorm
        assert "loudnorm=I=-16:TP=-1.5:LRA=11" in graph

        # No music bed → no sidechain
        assert "sidechaincompress" not in graph
        assert "[mraw]" not in graph

        # Final outputs labelled
        assert "[vout]" in graph
        assert "[aout]" in graph

    def test_with_music_bed_and_ducking(self, tmp_path):
        music = tmp_path / "music.mp3"
        music.write_bytes(b"FAKE_MP3")
        provider = CompilationFFmpegProvider()
        req = _make_request(
            tmp_path,
            num_clips=2,
            music_path=music,
            extra_config={
                "audio_normalize": True,
                "music_bed_volume": 0.25,
                "music_bed_ducking": True,
            },
        )
        graph = provider._build_filter_graph(req)

        # Music input is at index n=2
        assert "[2:a]volume=0.25" in graph
        assert "[mraw]" in graph

        # Sidechain ducking expands [acnorm] via asplit
        assert "[acnorm]asplit=2[ac_main][ac_side]" in graph
        assert "sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400" in graph

        # Final amix combines speech + ducked music
        assert "[ac_main][mducked]amix=inputs=2:duration=first:dropout_transition=0[aout]" in graph

    def test_with_music_no_ducking(self, tmp_path):
        music = tmp_path / "music.mp3"
        music.write_bytes(b"FAKE_MP3")
        provider = CompilationFFmpegProvider()
        req = _make_request(
            tmp_path,
            num_clips=2,
            music_path=music,
            extra_config={
                "audio_normalize": True,
                "music_bed_volume": 0.20,
                "music_bed_ducking": False,
            },
        )
        graph = provider._build_filter_graph(req)

        assert "sidechaincompress" not in graph
        assert "[acnorm][mraw]amix=inputs=2:duration=first:dropout_transition=0[aout]" in graph

    def test_silent_clip_uses_anullsrc(self, tmp_path):
        provider = CompilationFFmpegProvider()
        req = _make_request(tmp_path, num_clips=2, has_audio_per_clip=[True, False])
        graph = provider._build_filter_graph(req)

        # Audible clip uses [0:a]
        assert "[0:a]aresample" in graph
        # Silent clip synthesizes with anullsrc
        assert "anullsrc=channel_layout=stereo:sample_rate=48000" in graph
        assert "[a1]" in graph

    def test_audio_normalize_off_skips_loudnorm(self, tmp_path):
        provider = CompilationFFmpegProvider()
        req = _make_request(
            tmp_path,
            num_clips=2,
            extra_config={"audio_normalize": False},
        )
        graph = provider._build_filter_graph(req)
        assert "loudnorm" not in graph
        assert "[acraw]anull[acnorm]" in graph


class TestArgvBuilding:
    def test_argv_inputs_and_output(self, tmp_path):
        provider = CompilationFFmpegProvider()
        req = _make_request(tmp_path, num_clips=3)
        argv = provider._build_ffmpeg_args(req)

        # Three -i flags for clips, no music
        i_positions = [idx for idx, a in enumerate(argv) if a == "-i"]
        assert len(i_positions) == 3

        for i in range(3):
            assert str(req.clips[i].path) in argv

        assert argv[0] == "ffmpeg"
        assert "-filter_complex" in argv
        assert "-map" in argv
        assert "[vout]" in argv
        assert "[aout]" in argv
        assert argv[-1] == str(req.output_path)
        assert "-shortest" in argv

    def test_argv_includes_music_with_stream_loop(self, tmp_path):
        music = tmp_path / "music.mp3"
        music.write_bytes(b"FAKE_MP3")
        provider = CompilationFFmpegProvider()
        req = _make_request(tmp_path, num_clips=2, music_path=music)
        argv = provider._build_ffmpeg_args(req)

        # Music must be loaded with -stream_loop -1 (so amix duration=first cuts it
        # to speech length)
        idx = argv.index(str(music))
        assert argv[idx - 1] == "-i"
        assert "-stream_loop" in argv

    def test_render_no_clips_raises(self, tmp_path):
        provider = CompilationFFmpegProvider()
        work = tmp_path / "editor"
        work.mkdir()
        req = EditorRequest(
            visual_paths=[],
            visual_cues=[],
            voiceover_path=None,
            voiceover_timestamps=[],
            output_path=work / "final.mp4",
            work_dir=work,
            config=EditorConfig(resolution=(640, 360), fps=30),
            clips=None,
            music_path=None,
        )
        with pytest.raises(RuntimeError, match="request.clips is empty"):
            provider.render(req)


# --- Integration test (real ffmpeg) ---


_FFMPEG_AVAILABLE = shutil.which("ffmpeg") is not None


@pytest.mark.skipif(not _FFMPEG_AVAILABLE, reason="ffmpeg binary not installed")
class TestCompilationFFmpegIntegration:
    def test_render_concats_three_clips(self, tmp_path):
        """Generate three short test clips with tone audio, concat them, verify duration."""
        import subprocess

        clips: list[ClipAsset] = []
        # Use sine tones (not silence) so loudnorm doesn't NaN out.
        tones = [220, 440, 660]
        for i, (color, freq) in enumerate(zip(["red", "green", "blue"], tones)):
            path = tmp_path / f"src_{i}.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c={color}:size=160x120:duration=1:rate=15",
                    "-f",
                    "lavfi",
                    "-i",
                    f"sine=frequency={freq}:duration=1:sample_rate=48000",
                    "-shortest",
                    "-c:v",
                    "libx264",
                    "-c:a",
                    "aac",
                    "-pix_fmt",
                    "yuv420p",
                    str(path),
                ],
                check=True,
                capture_output=True,
            )
            clips.append(
                ClipAsset(
                    path=path,
                    duration_s=1.0,
                    source_url=f"https://example.com/{i}",
                    source_title=f"Clip {i}",
                    creator="test",
                    platform="youtube",
                    width=160,
                    height=120,
                    has_audio=True,
                )
            )

        work = tmp_path / "editor"
        work.mkdir()
        req = EditorRequest(
            visual_paths=[],
            visual_cues=[],
            voiceover_path=None,
            voiceover_timestamps=[],
            output_path=work / "final.mp4",
            work_dir=work,
            config=EditorConfig(resolution=(160, 120), fps=15),
            clips=clips,
            music_path=None,
        )

        provider = CompilationFFmpegProvider()
        assert provider.is_available()
        result = provider.render(req)
        assert result.video_path.exists()
        assert result.video_path.stat().st_size > 0
        assert result.duration == pytest.approx(3.0, abs=0.5)
