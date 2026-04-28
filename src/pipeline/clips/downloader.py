"""yt-dlp wrapper for downloading clips by URL.

Catches yt-dlp's DownloadError (which wraps geo-blocks, age-gates, removed
videos, network failures, etc.) and re-raises as our own DownloadError so
callers can distinguish 'this clip is unusable, try the next candidate'
from real bugs.
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.pipeline.clips.cache import cache_path, read_sidecar, write_sidecar
from src.pipeline.clips.providers import ClipAsset, ClipCandidate

logger = logging.getLogger(__name__)


class DownloadError(RuntimeError):
    """Raised when a clip cannot be downloaded — caller falls back to next candidate."""


def download_clip(
    candidate: ClipCandidate,
    cache_dir: Path,
) -> ClipAsset:
    """Download a clip via yt-dlp, with on-disk cache."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_path(cache_dir, candidate.source_url, ext="mp4")

    if target.exists():
        cached = read_sidecar(target)
        if cached is not None:
            logger.debug("Clip cache hit: %s", candidate.source_url)
            return cached

    try:
        import yt_dlp
    except ImportError as e:  # pragma: no cover — install-time only
        raise DownloadError(f"yt-dlp not installed: {e}") from e

    ydl_opts = {
        "outtmpl": str(target.with_suffix(".%(ext)s")),
        "format": "mp4/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "writeinfojson": False,
        "writesubtitles": False,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(candidate.source_url, download=True)
    except yt_dlp.utils.DownloadError as e:
        raise DownloadError(f"yt-dlp failed for {candidate.source_url}: {e}") from e
    except Exception as e:
        raise DownloadError(f"yt-dlp unexpected error for {candidate.source_url}: {e}") from e

    actual = _resolve_downloaded_path(target)
    if actual != target:
        actual.rename(target)
    if not target.exists():
        raise DownloadError(f"yt-dlp reported success but file missing: {target}")

    duration = float(info.get("duration") or 0.0)
    width = int(info.get("width") or 0)
    height = int(info.get("height") or 0)
    acodec = info.get("acodec")
    has_audio = bool(acodec and acodec != "none")

    asset = ClipAsset(
        path=target,
        duration_s=duration,
        source_url=candidate.source_url,
        source_title=candidate.source_title or info.get("title", "") or "Untitled",
        creator=candidate.creator or info.get("uploader", "") or "Unknown",
        platform=candidate.platform,
        license=candidate.license or info.get("license"),
        attribution_required=True,
        width=width,
        height=height,
        has_audio=has_audio,
    )
    write_sidecar(asset)
    return asset


def _resolve_downloaded_path(expected: Path) -> Path:
    """yt-dlp may produce a slightly different extension. Find the real file."""
    if expected.exists():
        return expected
    stem = expected.with_suffix("").name
    for sibling in expected.parent.glob(f"{stem}.*"):
        if sibling.is_file() and sibling.suffix != ".json":
            return sibling
    return expected
