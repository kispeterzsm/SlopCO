"""Compilation editor provider — concatenates downloaded clips with their original audio.

Single-pass ffmpeg invocation:
  - Per clip: scale/pad to target resolution, force fps and pixel format.
  - Per clip audio: resample to 48k stereo. Synthesize silence for video-only clips.
  - Concat all streams.
  - Loudnorm the concatenated speech track.
  - Optional music bed: loop, volume-attenuate, optionally sidechain-duck against
    speech, and amix into the final track.
  - H.264 + AAC mp4 output.

Hard-cut transitions only in MVP (`transition: hard-cut`). xfade/acrossfade is
deferred — see the v1.1 list in the plan.
"""

from __future__ import annotations

import logging
import shutil
import subprocess

from src.pipeline.editor.providers import (
    EditorProvider,
    EditorRequest,
    EditorResult,
    register_provider,
)

logger = logging.getLogger(__name__)

_SCALE_FLAGS = "force_original_aspect_ratio=decrease"


class CompilationFFmpegProvider(EditorProvider):
    """Assembles a compilation video from a list of pre-downloaded clips."""

    @property
    def name(self) -> str:
        return "compilation-ffmpeg"

    def is_available(self) -> bool:
        return shutil.which("ffmpeg") is not None

    def render(self, request: EditorRequest) -> EditorResult:
        if not request.clips:
            raise RuntimeError("CompilationFFmpegProvider.render: request.clips is empty")

        request.work_dir.mkdir(parents=True, exist_ok=True)

        argv = self._build_ffmpeg_args(request)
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

        total_duration = sum(c.duration_s for c in request.clips)
        return EditorResult(video_path=request.output_path, duration=total_duration)

    def _build_ffmpeg_args(self, request: EditorRequest) -> list[str]:
        cfg = request.config
        argv: list[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]

        for clip in request.clips or []:
            argv += ["-i", str(clip.path)]

        if request.music_path is not None:
            argv += ["-stream_loop", "-1", "-i", str(request.music_path)]

        filter_graph = self._build_filter_graph(request)
        argv += ["-filter_complex", filter_graph]

        argv += [
            "-map", "[vout]",
            "-map", "[aout]",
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

    def _build_filter_graph(self, request: EditorRequest) -> str:
        cfg = request.config
        width, height = cfg.resolution
        fps = cfg.fps
        clips = request.clips or []
        n = len(clips)

        chains: list[str] = []

        for i, clip in enumerate(clips):
            chains.append(
                f"[{i}:v]scale={width}:{height}:{_SCALE_FLAGS},"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"setsar=1,fps={fps},format=yuv420p[v{i}]"
            )
            if clip.has_audio:
                chains.append(
                    f"[{i}:a]aresample=async=1:first_pts=0,"
                    f"aformat=sample_rates=48000:channel_layouts=stereo[a{i}]"
                )
            else:
                chains.append(
                    f"anullsrc=channel_layout=stereo:sample_rate=48000:"
                    f"duration={clip.duration_s:.3f}[a{i}]"
                )

        concat_inputs = "".join(f"[v{i}][a{i}]" for i in range(n))
        chains.append(f"{concat_inputs}concat=n={n}:v=1:a=1[vc][acraw]")

        chains.append("[vc]null[vout]")

        if bool(cfg.extra.get("audio_normalize", True)):
            chains.append("[acraw]loudnorm=I=-16:TP=-1.5:LRA=11[acnorm]")
        else:
            chains.append("[acraw]anull[acnorm]")

        if request.music_path is not None:
            music_idx = n
            music_volume = float(cfg.extra.get("music_bed_volume", 0.25))
            ducking = bool(cfg.extra.get("music_bed_ducking", True))

            chains.append(
                f"[{music_idx}:a]volume={music_volume},"
                f"aformat=sample_rates=48000:channel_layouts=stereo[mraw]"
            )
            if ducking:
                chains.append("[acnorm]asplit=2[ac_main][ac_side]")
                chains.append(
                    "[mraw][ac_side]sidechaincompress="
                    "threshold=0.05:ratio=8:attack=20:release=400[mducked]"
                )
                chains.append(
                    "[ac_main][mducked]amix=inputs=2:duration=first:dropout_transition=0[aout]"
                )
            else:
                chains.append(
                    "[acnorm][mraw]amix=inputs=2:duration=first:dropout_transition=0[aout]"
                )
        else:
            chains.append("[acnorm]anull[aout]")

        return ";".join(chains)


register_provider("compilation-ffmpeg", CompilationFFmpegProvider)
