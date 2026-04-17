"""Tests for the thumbnail pipeline module."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.config import ChannelConfig
from src.pipeline.base import PipelineContext
from src.pipeline.thumbnail.module import ThumbnailModule
from src.pipeline.thumbnail.providers import (
    ThumbnailConfig,
    ThumbnailProvider,
    ThumbnailRequest,
    ThumbnailResult,
    _PROVIDERS,
    extract_title_text,
    get_provider,
    register_provider,
)


# --- Fixtures ---


def make_context(
    tmp_path: Path,
    *,
    topic: str = "5 Morning Habits That Changed My Health",
    thumbnail_provider: str | None = "pillow-only",
    thumbnail_config: dict | None = None,
) -> PipelineContext:
    channel_config = ChannelConfig(
        channel_id="test-channel",
        channel_name="Test Channel",
        pipeline={
            "scriptwriter": "claude",
            "voiceover": "edge-tts",
            "visuals": "placeholder",
            "editor": "ffmpeg-default",
            "thumbnail": thumbnail_provider,
            "thumbnail_config": thumbnail_config or {"brand_color": "#2ECC71"},
        },
    )
    return PipelineContext(
        channel_id="test-channel",
        video_id="test-video-001",
        topic=topic,
        keywords=["health", "habits"],
        output_dir=tmp_path,
        channel_config=channel_config,
    )


class FakeThumbnailProvider(ThumbnailProvider):
    """Deterministic thumbnail provider that writes a tiny stub file."""

    def __init__(self, *, available: bool = True) -> None:
        self._available = available
        self.requests: list[ThumbnailRequest] = []

    @property
    def name(self) -> str:
        return "fake-thumbnail"

    def is_available(self) -> bool:
        return self._available

    def generate(self, request: ThumbnailRequest) -> ThumbnailResult:
        self.requests.append(request)
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        request.output_path.write_bytes(b"FAKE_PNG_BYTES")
        return ThumbnailResult(thumbnail_path=request.output_path)


# --- Tests: extract_title_text ---


class TestExtractTitleText:
    def test_short_topic_stays_intact(self):
        result = extract_title_text("Morning Habits")
        assert result == "MORNING HABITS"

    def test_long_topic_truncated_to_max_words(self):
        result = extract_title_text("5 Morning Habits That Changed My Health")
        assert result == "5 MORNING HABITS THAT CHANGED"

    def test_custom_max_words(self):
        result = extract_title_text("A B C D E F G", max_words=3)
        assert result == "A B C"

    def test_empty_topic(self):
        result = extract_title_text("")
        assert result == ""

    def test_whitespace_stripped(self):
        result = extract_title_text("  Hello World  ")
        assert result == "HELLO WORLD"


# --- Tests: provider registry ---


class TestProviderRegistry:
    def test_register_and_get_roundtrip(self):
        register_provider("fake-thumbnail", FakeThumbnailProvider)
        try:
            provider = get_provider("fake-thumbnail")
            assert isinstance(provider, FakeThumbnailProvider)
        finally:
            _PROVIDERS.pop("fake-thumbnail", None)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown thumbnail provider"):
            get_provider("does-not-exist")

    def test_pillow_only_registered_by_default(self):
        assert "pillow-only" in _PROVIDERS


# --- Tests: ThumbnailConfig ---


class TestThumbnailConfig:
    def test_defaults(self):
        cfg = ThumbnailConfig()
        assert cfg.size == (1280, 720)
        assert cfg.text_color == "#FFFFFF"
        assert cfg.text_outline_color == "#000000"
        assert cfg.brand_color == "#FF0000"
        assert cfg.background_style == "gradient"

    def test_custom_values(self):
        cfg = ThumbnailConfig(
            size=(1920, 1080),
            brand_color="#2ECC71",
            background_style="solid",
        )
        assert cfg.size == (1920, 1080)
        assert cfg.brand_color == "#2ECC71"
        assert cfg.background_style == "solid"


# --- Tests: ThumbnailModule ---


class TestThumbnailModule:
    def test_name(self):
        assert ThumbnailModule().name == "thumbnail"

    def test_validate_input_requires_topic(self, tmp_path):
        ctx = make_context(tmp_path, topic="some topic")
        assert ThumbnailModule().validate_input(ctx) is True

    def test_validate_input_fails_on_empty_topic(self, tmp_path):
        ctx = make_context(tmp_path, topic="")
        assert ThumbnailModule().validate_input(ctx) is False

    def test_execute_calls_provider_and_sets_thumbnail_path(self, tmp_path):
        ctx = make_context(tmp_path)
        provider = FakeThumbnailProvider()
        module = ThumbnailModule(provider=provider)
        result = module.execute(ctx)

        assert len(provider.requests) == 1
        req = provider.requests[0]
        assert req.topic == ctx.topic
        assert req.output_path == tmp_path / "test-video-001" / "thumbnail" / "thumbnail.png"
        assert req.config.brand_color == "#2ECC71"

        assert result.thumbnail_path == req.output_path
        assert result.thumbnail_path.exists()

    def test_execute_uses_metadata_title_if_present(self, tmp_path):
        ctx = make_context(tmp_path)
        ctx.metadata["title"] = "Custom Title"
        provider = FakeThumbnailProvider()
        module = ThumbnailModule(provider=provider)
        module.execute(ctx)

        assert provider.requests[0].title_text == "Custom Title"

    def test_execute_extracts_title_from_topic_when_no_metadata(self, tmp_path):
        ctx = make_context(tmp_path, topic="Walking Is Great For You")
        provider = FakeThumbnailProvider()
        module = ThumbnailModule(provider=provider)
        module.execute(ctx)

        assert provider.requests[0].title_text == "WALKING IS GREAT FOR YOU"

    def test_execute_raises_when_provider_unavailable(self, tmp_path):
        ctx = make_context(tmp_path)
        provider = FakeThumbnailProvider(available=False)
        module = ThumbnailModule(provider=provider)
        with pytest.raises(RuntimeError, match="not available"):
            module.execute(ctx)


# --- Tests: PillowThumbnailProvider ---


class TestPillowThumbnailProvider:
    def test_is_available(self):
        pytest.importorskip("PIL")
        from src.pipeline.thumbnail.pillow_provider import PillowThumbnailProvider
        assert PillowThumbnailProvider().is_available() is True

    def test_name(self):
        from src.pipeline.thumbnail.pillow_provider import PillowThumbnailProvider
        assert PillowThumbnailProvider().name == "pillow-only"

    def test_generate_creates_correct_size_image(self, tmp_path):
        pytest.importorskip("PIL")
        from PIL import Image
        from src.pipeline.thumbnail.pillow_provider import PillowThumbnailProvider

        output = tmp_path / "thumb.png"
        config = ThumbnailConfig(size=(1280, 720), brand_color="#2ECC71")
        request = ThumbnailRequest(
            topic="Test Topic",
            title_text="TEST TOPIC",
            output_path=output,
            config=config,
        )

        provider = PillowThumbnailProvider()
        result = provider.generate(request)

        assert result.thumbnail_path.exists()
        img = Image.open(result.thumbnail_path)
        assert img.size == (1280, 720)

    def test_generate_gradient_mode(self, tmp_path):
        pytest.importorskip("PIL")
        from PIL import Image
        from src.pipeline.thumbnail.pillow_provider import PillowThumbnailProvider

        output = tmp_path / "thumb_gradient.png"
        config = ThumbnailConfig(
            size=(640, 360),
            brand_color="#FF0000",
            background_style="gradient",
        )
        request = ThumbnailRequest(
            topic="Gradient Test",
            title_text="GRADIENT TEST",
            output_path=output,
            config=config,
        )

        result = PillowThumbnailProvider().generate(request)
        img = Image.open(result.thumbnail_path)

        # Top should be darker than bottom
        top_pixel = img.getpixel((320, 0))
        bottom_pixel = img.getpixel((320, 359))
        assert sum(bottom_pixel) > sum(top_pixel)

    def test_generate_solid_mode(self, tmp_path):
        pytest.importorskip("PIL")
        from PIL import Image
        from src.pipeline.thumbnail.pillow_provider import PillowThumbnailProvider

        output = tmp_path / "thumb_solid.png"
        config = ThumbnailConfig(
            size=(320, 180),
            brand_color="#00FF00",
            background_style="solid",
        )
        request = ThumbnailRequest(
            topic="Solid Test",
            title_text="SOLID",
            output_path=output,
            config=config,
        )

        result = PillowThumbnailProvider().generate(request)
        img = Image.open(result.thumbnail_path)
        # A corner pixel should be the brand color (no text there)
        corner = img.getpixel((0, 0))
        assert corner == (0, 255, 0)
