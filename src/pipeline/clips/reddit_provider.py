"""Reddit clip discovery via PRAW (read-only).

Only includes posts that host downloadable video — Reddit-native (v.redd.it)
or cross-posts from YouTube/Streamable/etc. that yt-dlp can resolve. Direct
TikTok/Twitter cross-posts are excluded for MVP since their resolvers are
flakier; let v1.1 widen this filter.
"""

from __future__ import annotations

import logging
import os

from src.pipeline.clips.providers import ClipCandidate, ClipQuery, ClipsProvider

logger = logging.getLogger(__name__)


class RedditSubredditProvider(ClipsProvider):
    """Lists top posts from a subreddit and returns video clips."""

    @property
    def name(self) -> str:
        return "reddit-subreddit"

    def is_available(self) -> bool:
        return bool(
            os.getenv("REDDIT_CLIENT_ID")
            and os.getenv("REDDIT_CLIENT_SECRET")
            and os.getenv("REDDIT_USER_AGENT")
        )

    def discover(self, query: ClipQuery) -> list[ClipCandidate]:
        if query.platform != "reddit":
            return []
        sub_name = query.subreddit.strip().lstrip("r/").lstrip("/")
        if not sub_name:
            return []

        try:
            import praw
        except ImportError as e:  # pragma: no cover — install-time only
            logger.error("praw not installed: %s", e)
            return []

        try:
            reddit = praw.Reddit(
                client_id=os.environ["REDDIT_CLIENT_ID"],
                client_secret=os.environ["REDDIT_CLIENT_SECRET"],
                user_agent=os.environ["REDDIT_USER_AGENT"],
            )
            subreddit = reddit.subreddit(sub_name)
            limit = query.max_candidates
            if query.sort == "top":
                listing = subreddit.top(time_filter=query.time_window, limit=limit)
            elif query.sort == "hot":
                listing = subreddit.hot(limit=limit)
            else:
                listing = subreddit.new(limit=limit)
            posts = list(listing)
        except Exception as e:
            logger.error("Reddit discover failed for r/%s: %s", sub_name, e)
            return []

        candidates: list[ClipCandidate] = []
        for post in posts:
            if not _is_video_post(post):
                continue

            duration: float | None = None
            media = getattr(post, "media", None)
            if isinstance(media, dict):
                reddit_video = media.get("reddit_video")
                if isinstance(reddit_video, dict):
                    raw_dur = reddit_video.get("duration")
                    if raw_dur:
                        duration = float(raw_dur)

            permalink = getattr(post, "permalink", "") or ""
            url = f"https://www.reddit.com{permalink}" if permalink else getattr(post, "url", "")
            author = post.author.name if getattr(post, "author", None) else "[deleted]"

            candidates.append(
                ClipCandidate(
                    source_url=url,
                    source_title=getattr(post, "title", "") or "",
                    creator=f"u/{author}",
                    platform="reddit",
                    duration_s=duration,
                    license="reddit-user",
                    metadata={"subreddit": sub_name, "post_id": getattr(post, "id", "")},
                )
            )
        return candidates


def _is_video_post(post) -> bool:
    """True if this Reddit post hosts video content yt-dlp can download."""
    if getattr(post, "is_video", False):
        return True
    url = (getattr(post, "url", "") or "").lower()
    if "v.redd.it" in url:
        return True
    domain = (getattr(post, "domain", "") or "").lower()
    return any(d in domain for d in ("youtube.com", "youtu.be", "streamable.com"))
