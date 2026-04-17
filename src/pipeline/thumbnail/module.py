"""Thumbnail pipeline module — generates clickable YouTube thumbnails."""

from __future__ import annotations

import logging

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.thumbnail.providers import (
    ThumbnailConfig,
    ThumbnailProvider,
    ThumbnailRequest,
    extract_title_text,
    get_provider,
)

logger = logging.getLogger(__name__)


class ThumbnailModule(PipelineModule):
    """Runs the configured thumbnail provider and writes a thumbnail image."""

    def __init__(self, provider: ThumbnailProvider | None = None) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "thumbnail"

    def validate_input(self, context: PipelineContext) -> bool:
        return bool(context.topic)

    def execute(self, context: PipelineContext) -> PipelineContext:
        provider = self._resolve_provider(context)
        if not provider.is_available():
            raise RuntimeError(
                f"Thumbnail provider '{provider.name}' is not available. "
                "Check Pillow installation."
            )

        config = self._build_config(context)
        work_dir = context.output_dir / context.video_id / "thumbnail"
        work_dir.mkdir(parents=True, exist_ok=True)
        output_path = work_dir / "thumbnail.png"

        # Use metadata title if available, otherwise extract from topic
        title_text = context.metadata.get("title") or extract_title_text(context.topic)

        logger.info("Running thumbnail with provider '%s'", provider.name)

        request = ThumbnailRequest(
            topic=context.topic,
            title_text=title_text,
            output_path=output_path,
            config=config,
        )

        result = provider.generate(request)
        context.thumbnail_path = result.thumbnail_path

        logger.info("Thumbnail complete: %s", result.thumbnail_path)
        return context

    def _resolve_provider(self, context: PipelineContext) -> ThumbnailProvider:
        if self._provider is not None:
            return self._provider
        return get_provider(context.channel_config.pipeline.thumbnail)

    def _build_config(self, context: PipelineContext) -> ThumbnailConfig:
        raw = context.channel_config.pipeline.thumbnail_config or {}
        size = raw.get("size", (1280, 720))
        if isinstance(size, str) and "x" in size:
            w, h = size.split("x")
            size = (int(w), int(h))

        return ThumbnailConfig(
            size=tuple(size),
            text_font=str(raw.get("text_font", "Impact")),
            text_color=str(raw.get("text_color", "#FFFFFF")),
            text_outline_color=str(raw.get("text_outline", "#000000")),
            text_outline_width=int(raw.get("text_outline_width", 4)),
            brand_color=str(raw.get("brand_color", "#FF0000")),
            background_style=str(raw.get("background_style", "gradient")),
            extra=dict(raw),
        )
