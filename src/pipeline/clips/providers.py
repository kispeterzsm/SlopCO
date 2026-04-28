"""Clips provider abstraction — discovers clip candidates from a source platform.

Providers do *discovery only* — they return ClipCandidate lists from a search.
The actual yt-dlp download is shared across providers in `downloader.py`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ClipQuery:
    """One search definition — a query against one platform."""

    platform: str                       # "youtube" | "reddit"
    query: str = ""                     # YouTube: search term
    subreddit: str = ""                 # Reddit: subreddit name (no "r/")
    max_candidates: int = 25
    sort: str = "top"                   # Reddit: top | hot | new
    time_window: str = "week"           # Reddit: hour | day | week | month | year | all
    license_filter: str | None = None   # YouTube: "creativeCommon" | None
    extra: dict = field(default_factory=dict)


@dataclass
class ClipsConfig:
    """Channel-level config for the clips module — parsed from clips_config."""

    queries: list[ClipQuery] = field(default_factory=list)
    target_clip_count: int = 12
    min_clips: int = 3
    min_duration_s: float = 5.0
    max_duration_s: float = 60.0
    target_total_duration_s: float | None = None
    music_bed: str | None = None
    banned_terms: list[str] = field(default_factory=list)
    creator_allow_bonus: list[str] = field(default_factory=list)
    strict_filter: bool = False
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict) -> "ClipsConfig":
        raw = dict(raw or {})
        queries_raw = raw.get("queries") or []
        queries: list[ClipQuery] = []
        for q in queries_raw:
            q = dict(q or {})
            queries.append(
                ClipQuery(
                    platform=str(q.get("platform", "")),
                    query=str(q.get("query", "")),
                    subreddit=str(q.get("subreddit", "")),
                    max_candidates=int(q.get("max_candidates", 25)),
                    sort=str(q.get("sort", "top")),
                    time_window=str(q.get("time", q.get("time_window", "week"))),
                    license_filter=q.get("license_filter"),
                    extra={
                        k: v
                        for k, v in q.items()
                        if k
                        not in {
                            "platform",
                            "query",
                            "subreddit",
                            "max_candidates",
                            "sort",
                            "time",
                            "time_window",
                            "license_filter",
                        }
                    },
                )
            )

        target_total = raw.get("target_total_duration_s")
        return cls(
            queries=queries,
            target_clip_count=int(raw.get("target_clip_count", 12)),
            min_clips=int(raw.get("min_clips", 3)),
            min_duration_s=float(raw.get("min_duration_s", 5.0)),
            max_duration_s=float(raw.get("max_duration_s", 60.0)),
            target_total_duration_s=float(target_total) if target_total is not None else None,
            music_bed=raw.get("music_bed"),
            banned_terms=list(raw.get("banned_terms") or []),
            creator_allow_bonus=list(raw.get("creator_allow_bonus") or []),
            strict_filter=bool(raw.get("strict_filter", False)),
            extra=dict(raw),
        )


@dataclass
class ClipCandidate:
    """A clip discovered by a provider — pre-download."""

    source_url: str
    source_title: str
    creator: str
    platform: str
    duration_s: float | None = None
    license: str | None = None
    score: float = 0.0
    metadata: dict = field(default_factory=dict)


@dataclass
class ClipAsset:
    """A downloaded clip ready for editing."""

    path: Path
    duration_s: float
    source_url: str
    source_title: str
    creator: str
    platform: str
    license: str | None = None
    attribution_required: bool = True
    width: int = 0
    height: int = 0
    has_audio: bool = True


class ClipsProvider(ABC):
    """Discovers clip candidates from a source platform."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g., 'multi-source', 'youtube-search')."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider can run (credentials present, deps installed)."""
        ...

    @abstractmethod
    def discover(self, query: ClipQuery) -> list[ClipCandidate]:
        """Return candidates matching the query. Empty list on transient failure."""
        ...


# --- Registry ---

_PROVIDERS: dict[str, type[ClipsProvider]] = {}


def register_provider(name: str, cls: type[ClipsProvider]) -> None:
    """Register a clips provider by name."""
    _PROVIDERS[name] = cls


def get_provider(name: str) -> ClipsProvider:
    """Instantiate a registered clips provider."""
    if name not in _PROVIDERS:
        available = ", ".join(sorted(_PROVIDERS.keys())) or "(none)"
        raise ValueError(f"Unknown clips provider '{name}'. Available: {available}")
    return _PROVIDERS[name]()


def _register_defaults() -> None:
    """Register built-in providers."""
    from src.pipeline.clips.multi_source import MultiSourceProvider

    register_provider("multi-source", MultiSourceProvider)


_register_defaults()
