"""Uploader pipeline module — publishes videos to YouTube with metadata."""

from __future__ import annotations

import logging

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.uploader.metadata import generate_metadata
from src.pipeline.uploader.providers import (
    UploaderConfig,
    UploaderProvider,
    UploadRequest,
    get_provider,
)

logger = logging.getLogger(__name__)


class UploaderModule(PipelineModule):
    """Runs the configured uploader provider to publish a video."""

    def __init__(self, provider: UploaderProvider | None = None) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "uploader"

    def validate_input(self, context: PipelineContext) -> bool:
        return (
            context.final_video_path is not None
            and context.final_video_path.exists()
        )

    def execute(self, context: PipelineContext) -> PipelineContext:
        provider = self._resolve_provider(context)
        if not provider.is_available():
            raise RuntimeError(
                f"Uploader provider '{provider.name}' is not available. "
                "Check YouTube API credentials in .env "
                "(YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN)."
            )

        # Generate metadata if not already populated
        if "title" not in context.metadata:
            context.metadata.update(generate_metadata(context))

        config = self._build_config(context)

        logger.info("Running uploader with provider '%s'", provider.name)

        request = UploadRequest(
            video_path=context.final_video_path,
            thumbnail_path=context.thumbnail_path,
            title=context.metadata["title"],
            description=context.metadata["description"],
            tags=context.metadata.get("tags", []),
            category=context.metadata.get("category", config.category),
            privacy=context.metadata.get("privacy", config.privacy),
            config=config,
        )

        result = provider.upload(request)

        context.metadata["youtube_id"] = result.youtube_id
        context.metadata["youtube_url"] = result.youtube_url

        logger.info("Upload complete: %s", result.youtube_url)
        return context

    def _resolve_provider(self, context: PipelineContext) -> UploaderProvider:
        if self._provider is not None:
            return self._provider
        return get_provider(context.channel_config.pipeline.uploader)

    def _build_config(self, context: PipelineContext) -> UploaderConfig:
        raw = context.channel_config.pipeline.uploader_config or {}
        return UploaderConfig(
            privacy=str(raw.get("privacy", "private")),
            category=str(raw.get("category", "22")),
            default_language=str(raw.get("default_language", "en")),
            schedule_offset_hours=int(raw.get("schedule_offset_hours", 0)),
            notify_subscribers=bool(raw.get("notify_subscribers", True)),
            youtube_refresh_token_env=str(
                raw.get("youtube_refresh_token_env", "YOUTUBE_REFRESH_TOKEN")
            ),
            extra=dict(raw),
        )
