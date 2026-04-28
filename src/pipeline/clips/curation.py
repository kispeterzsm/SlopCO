"""Heuristic clip curation — score candidates and select the best ones.

MVP scoring is duration-window-midpoint match plus a creator allow-list bonus.
LLM-based ranking is deferred to v1.1.
"""

from __future__ import annotations

import logging

from src.pipeline.clips.providers import ClipCandidate, ClipsConfig

logger = logging.getLogger(__name__)


def select_clips(
    candidates: list[ClipCandidate],
    config: ClipsConfig,
) -> list[ClipCandidate]:
    """Filter, dedupe, score, and rank candidates.

    Filters drop clips whose title matches a banned term, whose duration is
    out-of-window (when known), and — in strict_filter mode — YouTube clips
    whose license is not creativeCommon.

    Ranking favours clips closer to the duration window's midpoint, with a
    bonus for creators in the allow-list. Returns the full ranked list — the
    caller decides how many to take, since the walk-and-download fallback
    needs spares.
    """
    midpoint = (config.min_duration_s + config.max_duration_s) / 2
    half_window = (config.max_duration_s - config.min_duration_s) / 2 or 1.0
    banned_lower = [t.lower() for t in config.banned_terms]
    allow_lower = {c.lower() for c in config.creator_allow_bonus}

    filtered: list[ClipCandidate] = []
    for c in candidates:
        title_lower = c.source_title.lower()
        if any(b and b in title_lower for b in banned_lower):
            continue
        if c.duration_s is not None:
            if c.duration_s < config.min_duration_s or c.duration_s > config.max_duration_s:
                continue
        if config.strict_filter and c.platform == "youtube":
            if c.license != "creativeCommon":
                continue

        if c.duration_s is None:
            score = -0.5
        else:
            distance = abs(c.duration_s - midpoint) / half_window
            score = 1.0 - min(distance, 1.0)
        if c.creator.lower() in allow_lower:
            score += 0.5

        c.score = round(score, 4)
        filtered.append(c)

    seen: set[str] = set()
    deduped: list[ClipCandidate] = []
    for c in filtered:
        if c.source_url in seen:
            continue
        seen.add(c.source_url)
        deduped.append(c)

    deduped.sort(key=lambda c: c.score, reverse=True)
    return deduped
