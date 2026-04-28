"""FFmpeg-based editor provider — single-pass filter_complex assembly."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from src.pipeline.editor.providers import (
    EditorProvider,
    EditorRequest,
    EditorResult,
)
from src.pipeline.editor.subtitles import build_srt

logger = logging.getLogger(__name__)

_ZOOM_MAX = 1.3
_SCALE_FLAGS = "force_original_aspect_ratio=decrease"


class FFmpegDefaultProvider(EditorProvider):
    """Assembles the final MP4 via a single ffmpeg invocation.

    Uses a filter_complex graph with per-visual scale/pad/zoompan chains,
    concat, and (optionally) a burned-in subtitles filter sourced from
    word-level voiceover timestamps.
    """

    @property
    def name(self) -> str:
        return "ffmpeg-default"

    def is_available(self) -> bool:
        return shutil.which("ffmpeg") is not None

    def render(self, request: EditorRequest) -> EditorResult:
        if not request.visual_paths:
            raise RuntimeError("FFmpegDefaultProvider.render: no visual_paths")
        if request.voiceover_path is None:
            raise RuntimeError("FFmpegDefaultProvider.render: voiceover_path is required")
        if len(request.visual_paths) != len(request.visual_cues):
            raise RuntimeError(
                "FFmpegDefaultProvider.render: visual_paths/visual_cues length mismatch"
            )

        request.work_dir.mkdir(parents=True, exist_ok=True)

        srt_rel: str | None = None
        srt_text = build_srt(request.voiceover_timestamps)
        if srt_text:
            srt_path = request.work_dir / "subs.srt"
            srt_path.write_text(srt_text, encoding="utf-8")
            srt_rel = srt_path.name

        argv = self._build_ffmpeg_args(request, srt_rel)
        logger.info("ffmpeg argv: %s", " ".join(argv))

        try:
            subprocess.run(
                argv,
                check=True,
                capture_output=True,
                text=True,
                cwd=str(request.work_dir),
            )
        except subprocess.CalledProcessError as exc:
            stderr_tail = "\n".join((exc.stderr or "").splitlines()[-40:])
            raise RuntimeError(
                f"ffmpeg failed with exit code {exc.returncode}:\n{stderr_tail}"
            ) from exc

        duration = self._compute_duration(request)
        return EditorResult(video_path=request.output_path, duration=duration)

    def _build_ffmpeg_args(
        self,
        request: EditorRequest,
        srt_rel: str | None,
    ) -> list[str]:
        cfg = request.config
        fps = cfg.fps
        width, height = cfg.resolution

        argv: list[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]

        durations = self._cue_durations(request, fps)

        for path, dur in zip(request.visual_paths, durations):
            if cfg.ken_burns:
                argv += ["-i", str(path)]
            else:
                argv += [
                    "-framerate", str(fps),
                    "-loop", "1",
                    "-t", f"{dur:.3f}",
                    "-i", str(path),
                ]

        argv += ["-i", str(request.voiceover_path)]
        audio_idx = len(request.visual_paths)

        filter_graph = self._build_filter_graph(
            num_visuals=len(request.visual_paths),
            durations=durations,
            width=width,
            height=height,
            fps=fps,
            ken_burns=cfg.ken_burns,
            srt_rel=srt_rel,
        )
        argv += ["-filter_complex", filter_graph]

        argv += [
            "-map", "[vout]",
            "-map", f"{audio_idx}:a",
            "-c:v", cfg.video_codec,
            "-pix_fmt", "yuv420p",
            "-preset", cfg.preset,
            "-crf", str(cfg.crf),
            "-c:a", cfg.audio_codec,
            "-b:a", cfg.audio_bitrate,
            "-shortest",
            str(request.output_path),
        ]
        return argv

    def _build_filter_graph(
        self,
        *,
        num_visuals: int,
        durations: list[float],
        width: int,
        height: int,
        fps: int,
        ken_burns: bool,
        srt_rel: str | None,
    ) -> str:
        chains: list[str] = []
        for i in range(num_visuals):
            dur = durations[i]
            total_frames = max(1, round(dur * fps))
            if ken_burns:
                denom = max(1, total_frames - 1)
                zoom_expr = f"1+{_ZOOM_MAX - 1:.3f}*on/{denom}"
                chain = (
                    f"[{i}:v]scale={width}:{height}:{_SCALE_FLAGS},"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
                    f"setsar=1,"
                    f"zoompan=z='{zoom_expr}':d={total_frames}"
                    f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                    f":s={width}x{height}:fps={fps}"
                )
            else:
                chain = (
                    f"[{i}:v]fps={fps},"
                    f"scale={width}:{height}:{_SCALE_FLAGS},"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
                    f"setsar=1"
                )
            chains.append(f"{chain}[v{i}]")

        concat_inputs = "".join(f"[v{i}]" for i in range(num_visuals))
        chains.append(f"{concat_inputs}concat=n={num_visuals}:v=1:a=0[vc]")

        if srt_rel:
            style = (
                "Fontsize=24,PrimaryColour=&H00FFFFFF&,OutlineColour=&H00000000&,"
                "BorderStyle=3,Outline=2,Alignment=2,MarginV=40"
            )
            chains.append(f"[vc]subtitles={srt_rel}:force_style='{style}'[vout]")
        else:
            chains.append("[vc]null[vout]")

        return ";".join(chains)

    def _cue_durations(self, request: EditorRequest, fps: int) -> list[float]:
        min_dur = 1.0 / fps
        durations: list[float] = []
        for cue in request.visual_cues:
            start = float(cue.get("timestamp_start", 0.0))
            end = float(cue.get("timestamp_end", 0.0))
            dur = end - start
            if dur <= 0:
                dur = min_dur
            durations.append(dur)
        return durations

    def _compute_duration(self, request: EditorRequest) -> float:
        cue_end = 0.0
        if request.visual_cues:
            cue_end = float(request.visual_cues[-1].get("timestamp_end", 0.0))
        voice_end = 0.0
        if request.voiceover_timestamps:
            voice_end = float(request.voiceover_timestamps[-1].get("end", 0.0))
        return max(cue_end, voice_end)
