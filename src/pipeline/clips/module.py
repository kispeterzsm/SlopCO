"""Clips pipeline module — discovers, curates, and downloads video clips.

Sits between voiceover and visuals in PIPELINE_ORDER. For compilation-style
channels, scriptwriter/voiceover/visuals are all set to "none" and this is
the only source of media; for narrated formats, this module is skipped via
`clips: none`.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.clips.curation import select_clips
from src.pipeline.clips.downloader import DownloadError, download_clip
from src.pipeline.clips.providers import (
    ClipAsset,
    ClipCandidate,
    ClipsConfig,
    ClipsProvider,
    get_provider,
)

logger = logging.getLogger(__name__)


class InsufficientClipsError(RuntimeError):
    """Raised when fewer than min_clips were successfully downloaded."""


class ClipsModule(PipelineModule):
    """Discovers, curates, and downloads compilation clips."""

    def __init__(self, provider: ClipsProvider | None = None) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "clips"

    def validate_input(self, context: PipelineContext) -> bool:
        clips_config = context.channel_config.pipeline.clips_config or {}
        return bool(clips_config.get("queries"))

    def execute(self, context: PipelineContext) -> PipelineContext:
        config = ClipsConfig.from_raw(context.channel_config.pipeline.clips_config or {})
        if not config.queries:
            raise RuntimeError("ClipsModule.execute: clips_config.queries is empty")

        provider = self._resolve_provider(context)
        if not provider.is_available():
            raise RuntimeError(
                f"Clips provider '{provider.name}' is not available. "
                "Check credentials/dependencies."
            )

        cache_root = context.output_dir.parent / ".clip_cache"

        candidates: list[ClipCandidate] = []
        for query in config.queries:
            found = provider.discover(query)
            label = query.query or query.subreddit or "(no-query)"
            logger.info(
                "ClipsModule: discovered %d candidates for platform=%s query=%r",
                len(found),
                query.platform,
                label,
            )
            candidates.extend(found)

        ranked = select_clips(candidates, config)
        logger.info("ClipsModule: %d candidates after curation", len(ranked))

        target = config.target_clip_count
        downloaded: list[ClipAsset] = []
        fallback_count = 0
        for cand in ranked:
            if len(downloaded) >= target:
                break
            platform_cache = cache_root / cand.platform
            try:
                asset = download_clip(cand, platform_cache)
            except DownloadError as e:
                logger.warning("ClipsModule: skipping %s — %s", cand.source_url, e)
                fallback_count += 1
                continue
            if asset.duration_s and (
                asset.duration_s < config.min_duration_s
                or asset.duration_s > config.max_duration_s
            ):
                logger.info(
                    "ClipsModule: dropping %s — duration %.1fs out of window",
                    cand.source_url,
                    asset.duration_s,
                )
                fallback_count += 1
                continue
            downloaded.append(asset)

        if len(downloaded) < config.min_clips:
            raise InsufficientClipsError(
                f"Only {len(downloaded)}/{config.target_clip_count} clips downloaded "
                f"(min required: {config.min_clips}). "
                "Consider widening the duration window or adding more queries."
            )

        logger.info(
            "ClipsModule: %d/%d clips downloaded (%d fallbacks consumed)",
            len(downloaded),
            config.target_clip_count,
            fallback_count,
        )

        clips_dir = context.output_dir / context.video_id / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        staged: list[ClipAsset] = []
        for i, asset in enumerate(downloaded):
            stage_path = clips_dir / f"clip_{i:03d}_{asset.path.name}"
            if not stage_path.exists():
                _link_or_copy(asset.path, stage_path)
            staged.append(
                ClipAsset(
                    path=stage_path,
                    duration_s=asset.duration_s,
                    source_url=asset.source_url,
                    source_title=asset.source_title,
                    creator=asset.creator,
                    platform=asset.platform,
                    license=asset.license,
                    attribution_required=asset.attribution_required,
                    width=asset.width,
                    height=asset.height,
                    has_audio=asset.has_audio,
                )
            )

        context.clips = staged
        context.metadata["clips"] = [
            {
                "source_title": a.source_title,
                "creator": a.creator,
                "source_url": a.source_url,
                "platform": a.platform,
                "license": a.license,
            }
            for a in staged
        ]

        if config.music_bed:
            music_path = Path(config.music_bed)
            if not music_path.is_absolute():
                vault_root = context.output_dir.parents[1]
                music_path = vault_root / config.music_bed
            if music_path.exists():
                context.music_path = music_path
            else:
                logger.warning("Music bed not found at %s; continuing without", music_path)

        return context

    def _resolve_provider(self, context: PipelineContext) -> ClipsProvider:
        if self._provider is not None:
            return self._provider
        provider_name = context.channel_config.pipeline.clips
        if not provider_name:
            raise RuntimeError("ClipsModule: pipeline.clips not configured")
        return get_provider(provider_name)


def _link_or_copy(src: Path, dst: Path) -> None:
    """Symlink src→dst, falling back to copy on filesystems that disallow symlinks."""
    try:
        dst.symlink_to(src.resolve())
    except OSError:
        shutil.copy2(src, dst)
