"""YouTube analytics utilities.

Fetches video and channel performance data from the YouTube Data API v3.
Saves reports to the channel's Analytics/ folder in the vault.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path

from src.core.config import default_vault_root
from src.core.vault import write_note

logger = logging.getLogger(__name__)

_TOKEN_URI = "https://oauth2.googleapis.com/token"


def fetch_video_analytics(
    youtube_id: str,
    refresh_token_env: str = "YOUTUBE_REFRESH_TOKEN",
) -> dict:
    """Fetch public statistics for a single video.

    Returns a dict with: title, views, likes, comments, published_at.
    """
    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", credentials=_build_credentials(refresh_token_env))

    response = youtube.videos().list(
        part="snippet,statistics",
        id=youtube_id,
    ).execute()

    items = response.get("items", [])
    if not items:
        raise ValueError(f"Video not found: {youtube_id}")

    video = items[0]
    stats = video.get("statistics", {})
    snippet = video.get("snippet", {})

    return {
        "youtube_id": youtube_id,
        "title": snippet.get("title", ""),
        "published_at": snippet.get("publishedAt", ""),
        "views": int(stats.get("viewCount", 0)),
        "likes": int(stats.get("likeCount", 0)),
        "comments": int(stats.get("commentCount", 0)),
    }


def fetch_channel_analytics(
    refresh_token_env: str = "YOUTUBE_REFRESH_TOKEN",
) -> dict:
    """Fetch channel-level statistics.

    Returns a dict with: channel_name, channel_id, subscribers, total_views, video_count.
    """
    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", credentials=_build_credentials(refresh_token_env))

    response = youtube.channels().list(
        part="snippet,statistics",
        mine=True,
    ).execute()

    items = response.get("items", [])
    if not items:
        raise ValueError("No channel found for authenticated account")

    channel = items[0]
    stats = channel.get("statistics", {})
    snippet = channel.get("snippet", {})

    return {
        "channel_name": snippet.get("title", ""),
        "channel_id": channel["id"],
        "subscribers": int(stats.get("subscriberCount", 0)),
        "total_views": int(stats.get("viewCount", 0)),
        "video_count": int(stats.get("videoCount", 0)),
    }


def save_analytics_report(
    channel_id: str,
    video_id: str,
    data: dict,
    vault_root: Path | None = None,
) -> Path:
    """Save an analytics report as a markdown note in the channel's Analytics/ folder.

    Returns the path to the written file.
    """
    vault = vault_root or default_vault_root()
    analytics_dir = vault / "03-Channels" / channel_id / "Analytics"
    analytics_dir.mkdir(parents=True, exist_ok=True)

    date_str = datetime.now().strftime("%Y-%m-%d")
    filename = f"{video_id}-{date_str}.md"
    report_path = analytics_dir / filename

    frontmatter = {
        "tags": ["analytics"],
        "video_id": video_id,
        "youtube_id": data.get("youtube_id", ""),
        "date": date_str,
        "views": data.get("views", 0),
        "likes": data.get("likes", 0),
        "comments": data.get("comments", 0),
    }

    body_lines = [
        f"# Analytics: {data.get('title', video_id)}",
        "",
        f"**Date:** {date_str}",
        f"**YouTube ID:** {data.get('youtube_id', 'N/A')}",
        "",
        "## Performance",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Views | {data.get('views', 0):,} |",
        f"| Likes | {data.get('likes', 0):,} |",
        f"| Comments | {data.get('comments', 0):,} |",
        "",
    ]

    write_note(report_path, frontmatter, "\n".join(body_lines))

    logger.info("Analytics report saved: %s", report_path)
    return report_path


def _build_credentials(refresh_token_env: str = "YOUTUBE_REFRESH_TOKEN"):
    """Build OAuth2 credentials from environment variables.

    Uses the per-channel refresh token env var, falling back to the default.
    """
    from google.oauth2.credentials import Credentials

    refresh_token = os.getenv(refresh_token_env) or os.getenv("YOUTUBE_REFRESH_TOKEN")
    if not refresh_token:
        raise RuntimeError(
            f"No YouTube refresh token found. Set {refresh_token_env} "
            f"(or YOUTUBE_REFRESH_TOKEN) in .env."
        )

    return Credentials(
        token=None,
        refresh_token=refresh_token,
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        token_uri=_TOKEN_URI,
    )
