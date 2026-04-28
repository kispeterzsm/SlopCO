"""Tests for the clips pipeline module — discovery, curation, download, staging."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.core.config import ChannelConfig
from src.pipeline.base import PipelineContext
from src.pipeline.clips.cache import (
    cache_path,
    read_sidecar,
    sidecar_path,
    url_hash,
    write_sidecar,
)
from src.pipeline.clips.curation import select_clips
from src.pipeline.clips.downloader import DownloadError
from src.pipeline.clips.module import ClipsModule, InsufficientClipsError
from src.pipeline.clips.multi_source import MultiSourceProvider
from src.pipeline.clips.providers import (
    ClipAsset,
    ClipCandidate,
    ClipQuery,
    ClipsConfig,
    ClipsProvider,
)
from src.pipeline.clips.youtube_provider import parse_iso8601_duration


# --- Fixtures ---


def _candidate(
    url: str,
    title: str = "Untitled",
    creator: str = "creator",
    platform: str = "youtube",
    duration_s: float | None = 15.0,
    license: str | None = None,
) -> ClipCandidate:
    return ClipCandidate(
        source_url=url,
        source_title=title,
        creator=creator,
        platform=platform,
        duration_s=duration_s,
        license=license,
    )


def _basic_config(**overrides) -> ClipsConfig:
    base = dict(
        target_clip_count=3,
        min_clips=2,
        min_duration_s=5.0,
        max_duration_s=30.0,
    )
    base.update(overrides)
    return ClipsConfig(**base)


def _make_context(
    tmp_path: Path,
    *,
    clips_config: dict,
    clips_provider: str = "multi-source",
) -> PipelineContext:
    channel_config = ChannelConfig(
        channel_id="test-comp",
        channel_name="Test Compilation",
        pipeline={
            "scriptwriter": "none",
            "voiceover": "none",
            "clips": clips_provider,
            "clips_config": clips_config,
            "visuals": "none",
            "editor": "compilation-ffmpeg",
        },
    )
    return PipelineContext(
        channel_id="test-comp",
        video_id="test-001",
        topic="t",
        keywords=[],
        output_dir=tmp_path,
        channel_config=channel_config,
    )


# --- ClipsConfig parsing ---


class TestClipsConfigFromRaw:
    def test_parses_queries_and_top_level(self):
        raw = {
            "queries": [
                {"platform": "youtube", "query": "cats", "max_candidates": 30, "license_filter": "creativeCommon"},
                {"platform": "reddit", "subreddit": "AnimalsBeingDerps", "sort": "top", "time": "month"},
            ],
            "target_clip_count": 8,
            "min_clips": 4,
            "min_duration_s": 3,
            "max_duration_s": 60,
            "music_bed": "music/bed.mp3",
            "strict_filter": True,
        }
        cfg = ClipsConfig.from_raw(raw)

        assert cfg.target_clip_count == 8
        assert cfg.min_clips == 4
        assert cfg.min_duration_s == 3.0
        assert cfg.max_duration_s == 60.0
        assert cfg.music_bed == "music/bed.mp3"
        assert cfg.strict_filter is True

        assert len(cfg.queries) == 2
        yt, rd = cfg.queries
        assert yt.platform == "youtube"
        assert yt.query == "cats"
        assert yt.max_candidates == 30
        assert yt.license_filter == "creativeCommon"
        assert rd.platform == "reddit"
        assert rd.subreddit == "AnimalsBeingDerps"
        assert rd.sort == "top"
        assert rd.time_window == "month"

    def test_defaults_apply(self):
        cfg = ClipsConfig.from_raw({})
        assert cfg.queries == []
        assert cfg.target_clip_count == 12
        assert cfg.min_clips == 3
        assert cfg.min_duration_s == 5.0
        assert cfg.max_duration_s == 60.0
        assert cfg.strict_filter is False

    def test_handles_none(self):
        cfg = ClipsConfig.from_raw(None)  # type: ignore[arg-type]
        assert cfg.queries == []


# --- Curation ---


class TestSelectClips:
    def test_drops_out_of_duration_window(self):
        cands = [
            _candidate("a", duration_s=2.0),       # too short
            _candidate("b", duration_s=15.0),
            _candidate("c", duration_s=120.0),     # too long
        ]
        kept = select_clips(cands, _basic_config())
        urls = [c.source_url for c in kept]
        assert urls == ["b"]

    def test_drops_banned_terms_case_insensitive(self):
        cands = [
            _candidate("a", title="Funny CAT moment"),
            _candidate("b", title="Cat in danger"),
            _candidate("c", title="Sleepy cat"),
        ]
        kept = select_clips(cands, _basic_config(banned_terms=["danger"]))
        assert {c.source_url for c in kept} == {"a", "c"}

    def test_dedupes_by_url(self):
        cands = [
            _candidate("dup", title="A"),
            _candidate("dup", title="B"),
            _candidate("uniq", title="C"),
        ]
        kept = select_clips(cands, _basic_config())
        assert sorted(c.source_url for c in kept) == ["dup", "uniq"]

    def test_orders_by_score_duration_midpoint(self):
        # midpoint = (5+30)/2 = 17.5
        cands = [
            _candidate("far", duration_s=29.0),     # far from midpoint
            _candidate("near", duration_s=18.0),    # close to midpoint
            _candidate("mid", duration_s=17.5),     # exact midpoint
        ]
        kept = select_clips(cands, _basic_config())
        assert [c.source_url for c in kept] == ["mid", "near", "far"]
        assert kept[0].score >= kept[1].score >= kept[2].score

    def test_creator_allow_bonus_promotes(self):
        # Same duration on both → same base score. Bonus must decide.
        cands = [
            _candidate("plain", duration_s=17.5, creator="someone"),
            _candidate("favored", duration_s=17.5, creator="GoodCatChannel"),
        ]
        kept = select_clips(
            cands,
            _basic_config(creator_allow_bonus=["goodcatchannel"]),
        )
        assert kept[0].source_url == "favored"
        assert kept[1].source_url == "plain"

    def test_strict_filter_drops_non_cc_youtube(self):
        cands = [
            _candidate("yt-cc", platform="youtube", license="creativeCommon"),
            _candidate("yt-std", platform="youtube", license="youtube"),
            _candidate("rd-any", platform="reddit", license="reddit-user"),
        ]
        kept = select_clips(cands, _basic_config(strict_filter=True))
        urls = {c.source_url for c in kept}
        assert "yt-std" not in urls
        assert "yt-cc" in urls
        assert "rd-any" in urls  # strict_filter only applies to youtube

    def test_unknown_duration_kept_with_penalty(self):
        cands = [
            _candidate("known", duration_s=18.0),
            _candidate("unknown", duration_s=None),
        ]
        kept = select_clips(cands, _basic_config())
        assert {c.source_url for c in kept} == {"known", "unknown"}
        # known should rank above unknown (positive score vs negative)
        assert kept[0].source_url == "known"


# --- Cache ---


class TestCache:
    def test_url_hash_is_stable(self):
        h1 = url_hash("https://www.youtube.com/watch?v=abc")
        h2 = url_hash("https://www.youtube.com/watch?v=abc")
        h3 = url_hash("https://www.youtube.com/watch?v=xyz")
        assert h1 == h2
        assert h1 != h3
        assert len(h1) == 40

    def test_cache_path_uses_hash(self, tmp_path):
        path = cache_path(tmp_path, "https://example.com/video", ext="mp4")
        assert path.parent == tmp_path
        assert path.suffix == ".mp4"
        assert len(path.stem) == 40

    def test_sidecar_roundtrip(self, tmp_path):
        path = tmp_path / "abc.mp4"
        path.write_bytes(b"x")
        asset = ClipAsset(
            path=path,
            duration_s=12.5,
            source_url="https://yt/abc",
            source_title="Hello",
            creator="someone",
            platform="youtube",
            license="creativeCommon",
            attribution_required=True,
            width=1920,
            height=1080,
            has_audio=True,
        )
        write_sidecar(asset)
        assert sidecar_path(path).exists()

        loaded = read_sidecar(path)
        assert loaded is not None
        assert loaded.path == path
        assert loaded.duration_s == 12.5
        assert loaded.source_url == "https://yt/abc"
        assert loaded.source_title == "Hello"
        assert loaded.creator == "someone"
        assert loaded.platform == "youtube"
        assert loaded.license == "creativeCommon"
        assert loaded.width == 1920
        assert loaded.height == 1080

    def test_sidecar_missing_returns_none(self, tmp_path):
        assert read_sidecar(tmp_path / "missing.mp4") is None


# --- YouTube ISO8601 duration parser ---


class TestParseIso8601Duration:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("PT15S", 15.0),
            ("PT1M30S", 90.0),
            ("PT1H", 3600.0),
            ("PT1H2M3S", 3723.0),
            ("PT0S", None),
            ("", None),
            ("invalid", None),
            ("PT3M", 180.0),
        ],
    )
    def test_cases(self, raw, expected):
        assert parse_iso8601_duration(raw) == expected


# --- MultiSourceProvider dispatch ---


class TestMultiSourceProvider:
    def test_unknown_platform_returns_empty(self, caplog):
        provider = MultiSourceProvider()
        result = provider.discover(ClipQuery(platform="tiktok"))
        assert result == []

    def test_dispatches_to_youtube_when_unavailable_returns_empty(self, monkeypatch):
        # No API key set → YouTubeSearchProvider.is_available() is False
        monkeypatch.delenv("YOUTUBE_DATA_API_KEY", raising=False)
        provider = MultiSourceProvider()
        result = provider.discover(ClipQuery(platform="youtube", query="cats"))
        assert result == []

    def test_dispatches_to_reddit_when_unavailable_returns_empty(self, monkeypatch):
        for var in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"):
            monkeypatch.delenv(var, raising=False)
        provider = MultiSourceProvider()
        result = provider.discover(ClipQuery(platform="reddit", subreddit="cats"))
        assert result == []


# --- ClipsModule ---


class _FakeProvider(ClipsProvider):
    """Always-available provider that returns canned candidates per query."""

    def __init__(self, candidates_per_query: list[list[ClipCandidate]]) -> None:
        self._batches = list(candidates_per_query)

    @property
    def name(self) -> str:
        return "fake-clips"

    def is_available(self) -> bool:
        return True

    def discover(self, query: ClipQuery) -> list[ClipCandidate]:
        if not self._batches:
            return []
        return self._batches.pop(0)


def _make_clip_asset(tmp_path: Path, url: str, duration_s: float = 15.0) -> ClipAsset:
    """Create a real on-disk file and a corresponding ClipAsset."""
    cache = tmp_path / ".clip_cache" / "youtube"
    cache.mkdir(parents=True, exist_ok=True)
    file = cache_path(cache, url, ext="mp4")
    file.write_bytes(b"FAKE_MP4")
    return ClipAsset(
        path=file,
        duration_s=duration_s,
        source_url=url,
        source_title=f"Title {url}",
        creator="creator",
        platform="youtube",
        license=None,
        attribution_required=True,
        width=1280,
        height=720,
        has_audio=True,
    )


class TestClipsModule:
    def test_validate_input_requires_queries(self, tmp_path):
        ctx = _make_context(tmp_path, clips_config={"queries": []})
        assert ClipsModule().validate_input(ctx) is False

        ctx = _make_context(tmp_path, clips_config={"queries": [{"platform": "youtube", "query": "x"}]})
        assert ClipsModule().validate_input(ctx) is True

    def test_execute_populates_clips_and_metadata(self, tmp_path):
        ctx = _make_context(
            tmp_path,
            clips_config={
                "queries": [{"platform": "youtube", "query": "cats"}],
                "target_clip_count": 2,
                "min_clips": 1,
                "min_duration_s": 5,
                "max_duration_s": 30,
            },
        )
        cands = [_candidate(f"u{i}", title=f"t{i}") for i in range(3)]
        provider = _FakeProvider([cands])

        def fake_download(candidate, cache_dir):
            return _make_clip_asset(tmp_path, candidate.source_url)

        with patch("src.pipeline.clips.module.download_clip", side_effect=fake_download):
            result = ClipsModule(provider=provider).execute(ctx)

        assert result.clips is not None
        assert len(result.clips) == 2
        assert all(c.path.exists() for c in result.clips)

        meta = result.metadata.get("clips")
        assert meta is not None
        assert len(meta) == 2
        for entry in meta:
            assert entry["source_title"]
            assert entry["creator"]
            assert entry["source_url"]
            assert entry["platform"] == "youtube"

    def test_execute_walks_fallback_on_download_failure(self, tmp_path):
        ctx = _make_context(
            tmp_path,
            clips_config={
                "queries": [{"platform": "youtube", "query": "cats"}],
                "target_clip_count": 2,
                "min_clips": 1,
                "min_duration_s": 5,
                "max_duration_s": 30,
            },
        )
        cands = [_candidate(f"u{i}") for i in range(5)]
        provider = _FakeProvider([cands])

        # First two downloads fail; next two succeed.
        attempts: list[str] = []

        def flaky_download(candidate, cache_dir):
            attempts.append(candidate.source_url)
            if len(attempts) <= 2:
                raise DownloadError(f"simulated failure for {candidate.source_url}")
            return _make_clip_asset(tmp_path, candidate.source_url)

        with patch("src.pipeline.clips.module.download_clip", side_effect=flaky_download):
            result = ClipsModule(provider=provider).execute(ctx)

        assert len(result.clips) == 2
        # Four download calls = 2 failures + 2 successes
        assert len(attempts) == 4

    def test_execute_raises_below_min_clips(self, tmp_path):
        ctx = _make_context(
            tmp_path,
            clips_config={
                "queries": [{"platform": "youtube", "query": "cats"}],
                "target_clip_count": 5,
                "min_clips": 3,
                "min_duration_s": 5,
                "max_duration_s": 30,
            },
        )
        cands = [_candidate(f"u{i}") for i in range(2)]
        provider = _FakeProvider([cands])

        with patch(
            "src.pipeline.clips.module.download_clip",
            side_effect=DownloadError("nope"),
        ):
            with pytest.raises(InsufficientClipsError):
                ClipsModule(provider=provider).execute(ctx)

    def test_execute_drops_clips_with_out_of_window_duration_post_download(self, tmp_path):
        ctx = _make_context(
            tmp_path,
            clips_config={
                "queries": [{"platform": "youtube", "query": "cats"}],
                "target_clip_count": 1,
                "min_clips": 1,
                "min_duration_s": 5,
                "max_duration_s": 30,
            },
        )
        cands = [_candidate(f"u{i}") for i in range(3)]
        provider = _FakeProvider([cands])

        # First two clips report out-of-window durations after download
        # (their pre-download duration was 15s but post-download says 60s).
        durations = [60.0, 60.0, 12.0]

        def fake_download(candidate, cache_dir):
            d = durations.pop(0)
            return _make_clip_asset(tmp_path, candidate.source_url, duration_s=d)

        with patch("src.pipeline.clips.module.download_clip", side_effect=fake_download):
            result = ClipsModule(provider=provider).execute(ctx)

        assert len(result.clips) == 1
        assert result.clips[0].duration_s == 12.0
