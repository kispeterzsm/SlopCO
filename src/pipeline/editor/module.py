"""Editor pipeline module — assembles voiceover + visuals into a final MP4."""

from __future__ import annotations

import logging

from src.pipeline._utils import parse_resolution
from src.pipeline.base import PipelineContext, PipelineModule

# Side-effect import: compilation_provider self-registers as 'compilation-ffmpeg'
# at the bottom of its module. We need to import it here so production callers
# of EditorModule pick up the registration.
from src.pipeline.editor import compilation_provider as _compilation_provider  # noqa: F401
from src.pipeline.editor.providers import (
    EditorConfig,
    EditorProvider,
    EditorRequest,
    get_provider,
)

logger = logging.getLogger(__name__)


class EditorModule(PipelineModule):
    """Runs the configured editor provider and writes a final MP4."""

    def __init__(self, provider: EditorProvider | None = None) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "editor"

    def validate_input(self, context: PipelineContext) -> bool:
        narrated_ready = (
            context.voiceover_path is not None
            and bool(context.visual_paths)
            and bool(context.visual_cues)
        )
        compilation_ready = bool(context.clips)
        return narrated_ready or compilation_ready

    def execute(self, context: PipelineContext) -> PipelineContext:
        provider = self._resolve_provider(context)
        if not provider.is_available():
            raise RuntimeError(
                f"Editor provider '{provider.name}' is not available. "
                "Check ffmpeg installation."
            )

        editor_config = self._build_editor_config(context)
        work_dir = context.output_dir / context.video_id / "editor"
        work_dir.mkdir(parents=True, exist_ok=True)
        output_path = work_dir / "final.mp4"

        logger.info("Running editor with provider '%s'", provider.name)

        request = EditorRequest(
            visual_paths=list(context.visual_paths or []),
            visual_cues=list(context.visual_cues or []),
            voiceover_path=context.voiceover_path,
            voiceover_timestamps=list(context.voiceover_timestamps or []),
            output_path=output_path,
            work_dir=work_dir,
            config=editor_config,
            clips=list(context.clips) if context.clips else None,
            music_path=context.music_path,
        )

        result = provider.render(request)
        context.final_video_path = result.video_path

        logger.info(
            "Editor complete: %s (%.1fs)",
            result.video_path,
            result.duration,
        )
        return context

    def _resolve_provider(self, context: PipelineContext) -> EditorProvider:
        if self._provider is not None:
            return self._provider
        return get_provider(context.channel_config.pipeline.editor)

    def _build_editor_config(self, context: PipelineContext) -> EditorConfig:
        raw = context.channel_config.pipeline.editor_config or {}

        return EditorConfig(
            resolution=parse_resolution(raw.get("resolution")),
            fps=int(raw.get("fps", 30)),
            subtitle_style=str(raw.get("subtitle_style", "")),
            ken_burns=bool(raw.get("ken_burns", True)),
            video_codec=str(raw.get("video_codec", "libx264")),
            audio_codec=str(raw.get("audio_codec", "aac")),
            audio_bitrate=str(raw.get("audio_bitrate", "192k")),
            crf=int(raw.get("crf", 23)),
            preset=str(raw.get("preset", "medium")),
            extra=dict(raw),
        )
