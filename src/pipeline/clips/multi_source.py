"""Dispatches per-query discovery to the right sub-provider by platform.

This is the only clips provider channels actually pick — sub-providers are
constructed lazily so a channel that only queries Reddit doesn't trip the
YouTube credential check, and vice versa.
"""

from __future__ import annotations

import logging

from src.pipeline.clips.providers import ClipCandidate, ClipQuery, ClipsProvider

logger = logging.getLogger(__name__)


class MultiSourceProvider(ClipsProvider):
    """Fans queries to a sub-provider based on query.platform."""

    @property
    def name(self) -> str:
        return "multi-source"

    def is_available(self) -> bool:
        return True

    def discover(self, query: ClipQuery) -> list[ClipCandidate]:
        sub = self._sub_provider(query.platform)
        if sub is None:
            logger.warning(
                "MultiSource: no provider for platform '%s'; skipping query",
                query.platform,
            )
            return []
        if not sub.is_available():
            logger.warning(
                "MultiSource: provider '%s' not available (missing credentials); "
                "skipping query for platform '%s'",
                sub.name,
                query.platform,
            )
            return []
        return sub.discover(query)

    @staticmethod
    def _sub_provider(platform: str) -> ClipsProvider | None:
        if platform == "youtube":
            from src.pipeline.clips.youtube_provider import YouTubeSearchProvider

            return YouTubeSearchProvider()
        if platform == "reddit":
            from src.pipeline.clips.reddit_provider import RedditSubredditProvider

            return RedditSubredditProvider()
        return None
