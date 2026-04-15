"""Visuals pipeline module — turns [VISUAL: ...] cues into image assets."""

from __future__ import annotations

import logging
from pathlib import Path

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.visuals.providers import (
    VisualConfig,
    VisualRequest,
    VisualsProvider,
    assign_cue_timings,
    get_provider,
)

logger = logging.getLogger(__name__)


class VisualsModule(PipelineModule):
    """Generates one image per visual cue and attaches paths to the context."""

    def __init__(self, provider: VisualsProvider | None = None) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "visuals"

    def validate_input(self, context: PipelineContext) -> bool:
        return bool(context.visual_cues)

    def execute(self, context: PipelineContext) -> PipelineContext:
        provider = self._resolve_provider(context)
        if not provider.is_available():
            raise RuntimeError(
                f"Visuals provider '{provider.name}' is not available. "
                "Check dependencies."
            )

        vis_config = self._build_visual_config(context)
        output_root = context.output_dir / context.video_id / "visuals"
        output_root.mkdir(parents=True, exist_ok=True)

        logger.info("Running visuals with provider '%s'", provider.name)

        cues = assign_cue_timings(
            context.visual_cues or [],
            context.script or "",
            context.voiceover_timestamps,
        )

        image_paths: list[Path] = []
        for cue in cues:
            request = VisualRequest(
                index=cue["index"],
                description=cue["description"],
                output_path=output_root / f"visual_{cue['index']:03d}.png",
                config=vis_config,
            )
            result = provider.generate(request)
            image_paths.append(result.image_path)

        context.visual_cues = cues
        context.visual_paths = image_paths

        logger.info("Visuals complete: %d images in %s", len(image_paths), output_root)
        return context

    def _resolve_provider(self, context: PipelineContext) -> VisualsProvider:
        if self._provider is not None:
            return self._provider
        return get_provider(context.channel_config.pipeline.visuals)

    def _build_visual_config(self, context: PipelineContext) -> VisualConfig:
        raw = context.channel_config.pipeline.visuals_config or {}

        style = str(raw.get("style", ""))
        aspect_ratio = str(raw.get("aspect_ratio", "16:9"))
        resolution = _parse_resolution(raw.get("resolution"))
        palette = list(raw.get("palette") or [])

        return VisualConfig(
            style=style,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            palette=palette,
            extra=dict(raw),
        )


def _parse_resolution(value) -> tuple[int, int]:
    if value is None:
        return (1280, 720)
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return (int(value[0]), int(value[1]))
    text = str(value).lower().replace(" ", "")
    for sep in ("x", "×", ","):
        if sep in text:
            w, h = text.split(sep, 1)
            return (int(w), int(h))
    raise ValueError(f"Cannot parse resolution: {value!r}")
