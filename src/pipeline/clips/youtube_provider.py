"""YouTube clip discovery via Data API v3 search.

Discovery only — actual downloads go through `downloader.py` (yt-dlp). The
Data API gives us titles, channel names, durations and license tags for
free up to ~100 search calls per project per day on the standard quota.
"""

from __future__ import annotations

import logging
import os
import re

from src.pipeline.clips.providers import ClipCandidate, ClipQuery, ClipsProvider

logger = logging.getLogger(__name__)


_ISO_DURATION_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


class YouTubeSearchProvider(ClipsProvider):
    """Searches YouTube for videos matching a query."""

    @property
    def name(self) -> str:
        return "youtube-search"

    def is_available(self) -> bool:
        return bool(os.getenv("YOUTUBE_DATA_API_KEY"))

    def discover(self, query: ClipQuery) -> list[ClipCandidate]:
        if query.platform != "youtube":
            return []
        if not query.query.strip():
            return []

        try:
            from googleapiclient.discovery import build
        except ImportError as e:  # pragma: no cover — install-time only
            logger.error("google-api-python-client not installed: %s", e)
            return []

        api_key = os.environ["YOUTUBE_DATA_API_KEY"]

        try:
            yt = build("youtube", "v3", developerKey=api_key, cache_discovery=False)

            search_params: dict = {
                "q": query.query,
                "part": "snippet",
                "type": "video",
                "videoEmbeddable": "true",
                "maxResults": min(query.max_candidates, 50),
                "safeSearch": "moderate",
            }
            if query.license_filter == "creativeCommon":
                search_params["videoLicense"] = "creativeCommon"

            search_resp = yt.search().list(**search_params).execute()
            items = search_resp.get("items", [])
            if not items:
                return []

            video_ids = [
                item["id"]["videoId"]
                for item in items
                if item.get("id", {}).get("videoId")
            ]
            if not video_ids:
                return []

            details_resp = (
                yt.videos()
                .list(part="contentDetails,snippet,status", id=",".join(video_ids))
                .execute()
            )
            details = {item["id"]: item for item in details_resp.get("items", [])}
        except Exception as e:
            logger.error("YouTube discover failed for %r: %s", query.query, e)
            return []

        candidates: list[ClipCandidate] = []
        for item in items:
            vid = item.get("id", {}).get("videoId")
            if not vid:
                continue
            snippet = item.get("snippet", {})
            detail = details.get(vid, {})
            content = detail.get("contentDetails", {})
            duration = parse_iso8601_duration(content.get("duration", ""))
            license_tag = detail.get("status", {}).get("license")  # "youtube" | "creativeCommon"

            candidates.append(
                ClipCandidate(
                    source_url=f"https://www.youtube.com/watch?v={vid}",
                    source_title=snippet.get("title", ""),
                    creator=snippet.get("channelTitle", ""),
                    platform="youtube",
                    duration_s=duration,
                    license=license_tag,
                    metadata={"video_id": vid},
                )
            )
        return candidates


def parse_iso8601_duration(s: str) -> float | None:
    """Parse YouTube's ISO 8601 duration (e.g. 'PT1M30S') into seconds."""
    if not s:
        return None
    m = _ISO_DURATION_RE.match(s)
    if not m:
        return None
    h, mi, sec = m.groups()
    total = int(h or 0) * 3600 + int(mi or 0) * 60 + int(sec or 0)
    return float(total) if total > 0 else None
