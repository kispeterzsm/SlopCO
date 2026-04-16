"""Tests for the visuals pipeline module."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.core.config import ChannelConfig
from src.pipeline._utils import parse_resolution
from src.pipeline.base import PipelineContext
from src.pipeline.visuals.module import VisualsModule
from src.pipeline.visuals.providers import (
    VisualConfig,
    VisualRequest,
    VisualResult,
    VisualsProvider,
    _PROVIDERS,
    assign_cue_timings,
    get_provider,
    register_provider,
)


# --- Fixtures ---


def make_context(
    tmp_path: Path,
    *,
    script: str | None = None,
    visual_cues: list[dict] | None = None,
    voiceover_timestamps: list[dict] | None = None,
    visuals_provider: str | None = "placeholder",
    visuals_config: dict | None = None,
) -> PipelineContext:
    channel_config = ChannelConfig(
        channel_id="test-channel",
        channel_name="Test Channel",
        pipeline={
            "scriptwriter": "claude",
            "voiceover": "edge-tts",
            "visuals": visuals_provider,
            "visuals_config": visuals_config
            or {
                "style": "solid color",
                "aspect_ratio": "16:9",
                "resolution": "320x180",
                "palette": ["#000000"],
            },
        },
    )
    ctx = PipelineContext(
        channel_id="test-channel",
        video_id="test-video-001",
        topic="Test",
        keywords=["test"],
        output_dir=tmp_path,
        channel_config=channel_config,
        script=script,
    )
    ctx.visual_cues = visual_cues
    ctx.voiceover_timestamps = voiceover_timestamps
    return ctx


class FakeVisualsProvider(VisualsProvider):
    """Deterministic visuals provider that writes tiny stub files."""

    def __init__(self, *, available: bool = True) -> None:
        self._available = available
        self.requests: list[VisualRequest] = []

    @property
    def name(self) -> str:
        return "fake-visuals"

    def is_available(self) -> bool:
        return self._available

    def generate(self, request: VisualRequest) -> VisualResult:
        self.requests.append(request)
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        request.output_path.write_bytes(b"FAKE_PNG_BYTES")
        return VisualResult(index=request.index, image_path=request.output_path)


# --- Tests: assign_cue_timings ---


class TestAssignCueTimings:
    def test_empty_cues_returns_empty(self):
        assert assign_cue_timings([], "", None) == []

    def test_no_voiceover_uses_fallback_timing(self):
        cues = [
            {"index": 0, "description": "first"},
            {"index": 1, "description": "second"},
        ]
        result = assign_cue_timings(cues, "[VISUAL: first] hi [VISUAL: second]", None)
        assert result[0]["timestamp_start"] == 0.0
        assert result[0]["timestamp_end"] == 5.0
        assert result[1]["timestamp_start"] == 5.0
        assert result[1]["timestamp_end"] == 10.0

    def test_two_cues_with_word_positioned_timestamps(self):
        script = "alpha beta [VISUAL: cue one] gamma delta epsilon [VISUAL: cue two] zeta"
        cues = [
            {"index": 0, "description": "cue one"},
            {"index": 1, "description": "cue two"},
        ]
        timestamps = [
            {"word": "alpha", "start": 0.0, "end": 0.5},
            {"word": "beta", "start": 0.5, "end": 1.0},
            {"word": "gamma", "start": 1.0, "end": 1.5},
            {"word": "delta", "start": 1.5, "end": 2.0},
            {"word": "epsilon", "start": 2.0, "end": 2.5},
            {"word": "zeta", "start": 2.5, "end": 3.0},
        ]
        result = assign_cue_timings(cues, script, timestamps)
        # First cue is always snapped to 0.0 so the video covers intro narration.
        assert result[0]["timestamp_start"] == 0.0
        # Second cue appears after 5 words total → timestamps[5].start
        assert result[0]["timestamp_end"] == 2.5
        assert result[1]["timestamp_start"] == 2.5
        # Last cue ends at last word's end
        assert result[1]["timestamp_end"] == 3.0

    def test_cue_at_start_snaps_to_zero(self):
        script = "[VISUAL: opener] hello world"
        cues = [{"index": 0, "description": "opener"}]
        timestamps = [
            {"word": "hello", "start": 0.1, "end": 0.5},
            {"word": "world", "start": 0.5, "end": 1.0},
        ]
        result = assign_cue_timings(cues, script, timestamps)
        assert result[0]["timestamp_start"] == 0.0
        assert result[0]["timestamp_end"] == 1.0

    def test_first_cue_always_starts_at_zero(self):
        """Even when the first [VISUAL: ...] marker sits well into the narration,
        cue 0 must start at 0.0 so the ffmpeg concat spans the full audio and
        -shortest doesn't trim the intro tail."""
        script = "alpha beta gamma delta [VISUAL: first] epsilon [VISUAL: second] zeta"
        cues = [
            {"index": 0, "description": "first"},
            {"index": 1, "description": "second"},
        ]
        timestamps = [
            {"word": "alpha", "start": 0.0, "end": 1.0},
            {"word": "beta", "start": 1.0, "end": 2.0},
            {"word": "gamma", "start": 2.0, "end": 3.0},
            {"word": "delta", "start": 3.0, "end": 4.0},
            {"word": "epsilon", "start": 4.0, "end": 5.0},
            {"word": "zeta", "start": 5.0, "end": 6.0},
        ]
        result = assign_cue_timings(cues, script, timestamps)
        assert result[0]["timestamp_start"] == 0.0
        # Total duration covered must equal full audio (0 → last word end).
        total = result[-1]["timestamp_end"] - result[0]["timestamp_start"]
        assert total == 6.0

    def test_cue_at_end_uses_last_word_end(self):
        script = "hello world [VISUAL: outro]"
        cues = [{"index": 0, "description": "outro"}]
        timestamps = [
            {"word": "hello", "start": 0.0, "end": 0.5},
            {"word": "world", "start": 0.5, "end": 1.0},
        ]
        result = assign_cue_timings(cues, script, timestamps)
        # First-and-only cue snaps to 0.0; end is last word's end.
        assert result[0]["timestamp_start"] == 0.0
        assert result[0]["timestamp_end"] == 1.0

    def test_preserves_index_and_description(self):
        cues = [{"index": 7, "description": "weird index"}]
        result = assign_cue_timings(cues, "[VISUAL: weird index]", None)
        assert result[0]["index"] == 7
        assert result[0]["description"] == "weird index"


# --- Tests: provider registry ---


class TestProviderRegistry:
    def test_register_and_get_roundtrip(self):
        register_provider("fake-visuals", FakeVisualsProvider)
        try:
            provider = get_provider("fake-visuals")
            assert isinstance(provider, FakeVisualsProvider)
        finally:
            _PROVIDERS.pop("fake-visuals", None)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown visuals provider"):
            get_provider("does-not-exist")

    def test_placeholder_registered_by_default(self):
        assert "placeholder" in _PROVIDERS


# --- Tests: VisualsModule ---


class TestVisualsModule:
    def test_name(self):
        assert VisualsModule().name == "visuals"

    def test_validate_input_requires_visual_cues(self, tmp_path):
        ctx = make_context(tmp_path, visual_cues=None)
        assert VisualsModule().validate_input(ctx) is False

        ctx = make_context(tmp_path, visual_cues=[])
        assert VisualsModule().validate_input(ctx) is False

        ctx = make_context(
            tmp_path, visual_cues=[{"index": 0, "description": "a"}]
        )
        assert VisualsModule().validate_input(ctx) is True

    def test_execute_generates_one_image_per_cue(self, tmp_path):
        provider = FakeVisualsProvider()
        cues = [
            {"index": 0, "description": "first"},
            {"index": 1, "description": "second"},
            {"index": 2, "description": "third"},
        ]
        ctx = make_context(
            tmp_path,
            script="[VISUAL: first] a b [VISUAL: second] c d [VISUAL: third]",
            visual_cues=cues,
            voiceover_timestamps=[
                {"word": "a", "start": 0.0, "end": 0.5},
                {"word": "b", "start": 0.5, "end": 1.0},
                {"word": "c", "start": 1.0, "end": 1.5},
                {"word": "d", "start": 1.5, "end": 2.0},
            ],
        )

        module = VisualsModule(provider=provider)
        result = module.execute(ctx)

        assert len(provider.requests) == 3
        assert result.visual_paths is not None
        assert len(result.visual_paths) == 3
        for path in result.visual_paths:
            assert path.exists()
            assert path.parent == tmp_path / "test-video-001" / "visuals"

        # Enriched cues retain index/description and gain timing fields
        for cue in result.visual_cues:
            assert "timestamp_start" in cue
            assert "timestamp_end" in cue

    def test_execute_uses_indexed_filenames(self, tmp_path):
        provider = FakeVisualsProvider()
        cues = [
            {"index": 0, "description": "a"},
            {"index": 1, "description": "b"},
        ]
        ctx = make_context(tmp_path, visual_cues=cues, script="[VISUAL: a] [VISUAL: b]")
        module = VisualsModule(provider=provider)
        result = module.execute(ctx)

        names = sorted(p.name for p in result.visual_paths)
        assert names == ["visual_000.png", "visual_001.png"]

    def test_execute_raises_when_provider_unavailable(self, tmp_path):
        provider = FakeVisualsProvider(available=False)
        ctx = make_context(
            tmp_path, visual_cues=[{"index": 0, "description": "x"}]
        )
        module = VisualsModule(provider=provider)
        with pytest.raises(RuntimeError, match="not available"):
            module.execute(ctx)


# --- Tests: parse_resolution ---


class TestParseResolution:
    def test_default_when_none(self):
        assert parse_resolution(None) == (1280, 720)

    def test_string_format(self):
        assert parse_resolution("1920x1080") == (1920, 1080)

    def test_string_with_spaces(self):
        assert parse_resolution(" 1280 x 720 ") == (1280, 720)

    def test_list_or_tuple(self):
        assert parse_resolution([640, 360]) == (640, 360)
        assert parse_resolution((800, 450)) == (800, 450)

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            parse_resolution("not-a-resolution")


# --- Tests: PlaceholderProvider (real Pillow) ---


PIL = pytest.importorskip("PIL")


class TestPlaceholderProvider:
    def _make_request(self, tmp_path: Path, index: int = 0, palette=None, description="hello world"):
        return VisualRequest(
            index=index,
            description=description,
            output_path=tmp_path / f"visual_{index}.png",
            config=VisualConfig(
                resolution=(320, 180),
                palette=palette or [],
            ),
        )

    def test_generate_writes_png(self, tmp_path):
        from src.pipeline.visuals.placeholder_provider import PlaceholderProvider

        provider = PlaceholderProvider()
        assert provider.is_available() is True

        req = self._make_request(tmp_path)
        result = provider.generate(req)

        assert result.image_path.exists()
        assert result.image_path.suffix == ".png"

        from PIL import Image
        with Image.open(result.image_path) as img:
            assert img.size == (320, 180)

    def test_palette_rotation_yields_distinct_backgrounds(self, tmp_path):
        from PIL import Image
        from src.pipeline.visuals.placeholder_provider import PlaceholderProvider

        provider = PlaceholderProvider()
        palette = ["#ff0000", "#00ff00", "#0000ff"]
        top_left_pixels = []
        for i in range(3):
            req = self._make_request(tmp_path, index=i, palette=palette, description="")
            provider.generate(req)
            with Image.open(req.output_path) as img:
                top_left_pixels.append(img.getpixel((0, 0)))

        assert len(set(top_left_pixels)) == 3

    def test_empty_palette_uses_default(self, tmp_path):
        from src.pipeline.visuals.placeholder_provider import PlaceholderProvider

        provider = PlaceholderProvider()
        req = self._make_request(tmp_path, palette=[])
        result = provider.generate(req)
        assert result.image_path.exists()

    def test_long_description_does_not_crash(self, tmp_path):
        from src.pipeline.visuals.placeholder_provider import PlaceholderProvider

        long_text = "Lorem ipsum dolor sit amet, " * 20
        provider = PlaceholderProvider()
        req = self._make_request(tmp_path, description=long_text)
        result = provider.generate(req)
        assert result.image_path.exists()


# --- Tests: PexelsStockProvider ---


def _make_pexels_request(tmp_path: Path, index: int = 0, description: str = "mountain landscape"):
    return VisualRequest(
        index=index,
        description=description,
        output_path=tmp_path / "channel" / "video" / "visuals" / f"visual_{index:03d}.png",
        config=VisualConfig(resolution=(320, 180)),
    )


def _fake_search_response(photo_id: int = 42) -> dict:
    """Minimal Pexels search API response with one photo."""
    return {
        "photos": [
            {
                "id": photo_id,
                "src": {
                    "original": f"https://images.pexels.com/photos/{photo_id}/original.jpeg",
                    "large2x": f"https://images.pexels.com/photos/{photo_id}/large2x.jpeg",
                    "large": f"https://images.pexels.com/photos/{photo_id}/large.jpeg",
                },
            }
        ]
    }


def _fake_image_bytes(width: int = 640, height: int = 480) -> bytes:
    """A tiny valid JPEG for mocking download responses."""
    from PIL import Image
    import io

    img = Image.new("RGB", (width, height), (100, 150, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class TestPexelsStockProvider:
    def test_is_available_with_key(self, monkeypatch):
        from src.pipeline.visuals.stock_provider import PexelsStockProvider

        monkeypatch.setenv("PEXELS_API_KEY", "test-key-123")
        assert PexelsStockProvider().is_available() is True

    def test_is_available_without_key(self, monkeypatch):
        from src.pipeline.visuals.stock_provider import PexelsStockProvider

        monkeypatch.delenv("PEXELS_API_KEY", raising=False)
        assert PexelsStockProvider().is_available() is False

    def test_generate_downloads_and_resizes(self, tmp_path, monkeypatch):
        from src.pipeline.visuals.stock_provider import PexelsStockProvider

        monkeypatch.setenv("PEXELS_API_KEY", "test-key")
        req = _make_pexels_request(tmp_path)

        search_resp = MagicMock()
        search_resp.status_code = 200
        search_resp.json.return_value = _fake_search_response(42)
        search_resp.headers = {"X-Ratelimit-Remaining": "190"}

        download_resp = MagicMock()
        download_resp.status_code = 200
        download_resp.content = _fake_image_bytes()
        download_resp.raise_for_status = MagicMock()

        import httpx

        def mock_get(url, **kwargs):
            if "api.pexels.com" in url:
                return search_resp
            return download_resp

        monkeypatch.setattr(httpx, "get", mock_get)
        result = PexelsStockProvider().generate(req)

        assert result.image_path.exists()
        assert result.image_path == req.output_path

        from PIL import Image

        with Image.open(result.image_path) as img:
            assert img.size == (320, 180)

    def test_generate_falls_back_on_empty_search(self, tmp_path, monkeypatch):
        from src.pipeline.visuals.stock_provider import PexelsStockProvider

        monkeypatch.setenv("PEXELS_API_KEY", "test-key")
        req = _make_pexels_request(tmp_path, description="xyzzy_nonexistent_query_12345")

        empty_resp = MagicMock()
        empty_resp.status_code = 200
        empty_resp.json.return_value = {"photos": []}
        empty_resp.headers = {"X-Ratelimit-Remaining": "190"}

        import httpx

        monkeypatch.setattr(httpx, "get", lambda url, **kwargs: empty_resp)
        result = PexelsStockProvider().generate(req)

        # Should still produce a valid image (placeholder fallback)
        assert result.image_path.exists()

    def test_generate_falls_back_on_http_error(self, tmp_path, monkeypatch):
        from src.pipeline.visuals.stock_provider import PexelsStockProvider

        monkeypatch.setenv("PEXELS_API_KEY", "test-key")
        req = _make_pexels_request(tmp_path)

        import httpx

        def mock_get(url, **kwargs):
            raise httpx.ConnectError("connection refused")

        monkeypatch.setattr(httpx, "get", mock_get)
        # Patch time.sleep to avoid real delays in tests
        monkeypatch.setattr("time.sleep", lambda _: None)

        result = PexelsStockProvider().generate(req)
        assert result.image_path.exists()  # placeholder fallback

    def test_generate_falls_back_on_rate_limit(self, tmp_path, monkeypatch):
        from src.pipeline.visuals.stock_provider import PexelsStockProvider

        monkeypatch.setenv("PEXELS_API_KEY", "test-key")
        req = _make_pexels_request(tmp_path)

        rate_limited = MagicMock()
        rate_limited.status_code = 429
        rate_limited.headers = {}

        import httpx

        monkeypatch.setattr(httpx, "get", lambda url, **kwargs: rate_limited)

        result = PexelsStockProvider().generate(req)
        assert result.image_path.exists()  # placeholder fallback

    def test_cache_avoids_redownload(self, tmp_path, monkeypatch):
        from src.pipeline.visuals.stock_provider import PexelsStockProvider

        monkeypatch.setenv("PEXELS_API_KEY", "test-key")

        search_resp = MagicMock()
        search_resp.status_code = 200
        search_resp.json.return_value = _fake_search_response(99)
        search_resp.headers = {"X-Ratelimit-Remaining": "190"}

        download_call_count = 0
        image_bytes = _fake_image_bytes()

        download_resp = MagicMock()
        download_resp.status_code = 200
        download_resp.content = image_bytes
        download_resp.raise_for_status = MagicMock()

        import httpx

        def mock_get(url, **kwargs):
            nonlocal download_call_count
            if "api.pexels.com" in url:
                return search_resp
            download_call_count += 1
            return download_resp

        monkeypatch.setattr(httpx, "get", mock_get)
        provider = PexelsStockProvider()

        req1 = _make_pexels_request(tmp_path, index=0)
        provider.generate(req1)
        assert download_call_count == 1

        req2 = _make_pexels_request(tmp_path, index=1)
        provider.generate(req2)
        # Same photo ID (99) should be cached — no second download
        assert download_call_count == 1

    def test_pexels_registered_by_default(self):
        assert "pexels" in _PROVIDERS


# --- Tests: _simplify_query ---


class TestSimplifyQuery:
    def test_strips_stop_words(self):
        from src.pipeline.visuals.stock_provider import _simplify_query

        assert _simplify_query("a dramatic close-up of the ocean") == "ocean"

    def test_keeps_content_words(self):
        from src.pipeline.visuals.stock_provider import _simplify_query

        assert _simplify_query("mountain landscape sunset") == "mountain landscape sunset"

    def test_limits_to_four_words(self):
        from src.pipeline.visuals.stock_provider import _simplify_query

        result = _simplify_query("red blue green yellow purple orange")
        assert len(result.split()) == 4

    def test_empty_input(self):
        from src.pipeline.visuals.stock_provider import _simplify_query

        assert _simplify_query("") == ""

    def test_all_stop_words(self):
        from src.pipeline.visuals.stock_provider import _simplify_query

        assert _simplify_query("a the of in on") == ""
