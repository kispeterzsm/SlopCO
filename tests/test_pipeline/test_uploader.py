"""Tests for the uploader pipeline module."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.config import ChannelConfig
from src.pipeline.base import PipelineContext
from src.pipeline.uploader.module import UploaderModule
from src.pipeline.uploader.providers import (
    UploaderConfig,
    UploaderProvider,
    UploadRequest,
    UploadResult,
    _PROVIDERS,
    get_provider,
    register_provider,
)


# --- Fixtures ---


def make_context(
    tmp_path: Path,
    *,
    final_video_path: Path | None = None,
    thumbnail_path: Path | None = None,
    uploader_provider: str | None = "youtube-api",
    uploader_config: dict | None = None,
) -> PipelineContext:
    channel_config = ChannelConfig(
        channel_id="test-channel",
        channel_name="Test Channel",
        pipeline={
            "scriptwriter": "claude",
            "voiceover": "edge-tts",
            "visuals": "placeholder",
            "editor": "ffmpeg-default",
            "thumbnail": "pillow-only",
            "uploader": uploader_provider,
            "uploader_config": uploader_config or {"privacy": "unlisted", "category": "26"},
        },
    )
    ctx = PipelineContext(
        channel_id="test-channel",
        video_id="test-video-001",
        topic="5 Morning Habits That Changed My Health",
        keywords=["health", "habits", "morning routine"],
        output_dir=tmp_path,
        channel_config=channel_config,
        script="# 5 Morning Habits\n\nFirst sentence. Second sentence.",
    )
    ctx.final_video_path = final_video_path
    ctx.thumbnail_path = thumbnail_path
    return ctx


class FakeUploaderProvider(UploaderProvider):
    """Deterministic uploader provider for testing."""

    def __init__(self, *, available: bool = True) -> None:
        self._available = available
        self.requests: list[UploadRequest] = []

    @property
    def name(self) -> str:
        return "fake-uploader"

    def is_available(self) -> bool:
        return self._available

    def upload(self, request: UploadRequest) -> UploadResult:
        self.requests.append(request)
        return UploadResult(
            youtube_id="FAKE_VIDEO_ID",
            youtube_url="https://youtu.be/FAKE_VIDEO_ID",
        )


# --- Tests: provider registry ---


class TestProviderRegistry:
    def test_register_and_get_roundtrip(self):
        register_provider("fake-uploader", FakeUploaderProvider)
        try:
            provider = get_provider("fake-uploader")
            assert isinstance(provider, FakeUploaderProvider)
        finally:
            _PROVIDERS.pop("fake-uploader", None)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown uploader provider"):
            get_provider("does-not-exist")

    def test_youtube_api_registered_by_default(self):
        assert "youtube-api" in _PROVIDERS


# --- Tests: UploaderConfig ---


class TestUploaderConfig:
    def test_defaults(self):
        cfg = UploaderConfig()
        assert cfg.privacy == "private"
        assert cfg.category == "22"
        assert cfg.default_language == "en"
        assert cfg.schedule_offset_hours == 0
        assert cfg.notify_subscribers is True

    def test_custom_values(self):
        cfg = UploaderConfig(privacy="unlisted", category="26")
        assert cfg.privacy == "unlisted"
        assert cfg.category == "26"


# --- Tests: UploaderModule ---


class TestUploaderModule:
    def test_name(self):
        assert UploaderModule().name == "uploader"

    def test_validate_input_requires_final_video(self, tmp_path):
        ctx = make_context(tmp_path)
        assert UploaderModule().validate_input(ctx) is False

    def test_validate_input_requires_file_exists(self, tmp_path):
        ctx = make_context(tmp_path, final_video_path=tmp_path / "nonexistent.mp4")
        assert UploaderModule().validate_input(ctx) is False

    def test_validate_input_passes_when_video_exists(self, tmp_path):
        video = tmp_path / "final.mp4"
        video.write_bytes(b"FAKE_MP4")
        ctx = make_context(tmp_path, final_video_path=video)
        assert UploaderModule().validate_input(ctx) is True

    def test_execute_calls_provider_and_sets_metadata(self, tmp_path):
        video = tmp_path / "final.mp4"
        video.write_bytes(b"FAKE_MP4")
        thumb = tmp_path / "thumb.png"
        thumb.write_bytes(b"FAKE_PNG")

        ctx = make_context(tmp_path, final_video_path=video, thumbnail_path=thumb)
        provider = FakeUploaderProvider()
        module = UploaderModule(provider=provider)
        result = module.execute(ctx)

        assert len(provider.requests) == 1
        req = provider.requests[0]
        assert req.video_path == video
        assert req.thumbnail_path == thumb
        assert req.title  # metadata was generated
        assert req.privacy == "unlisted"
        assert req.category == "26"

        assert result.metadata["youtube_id"] == "FAKE_VIDEO_ID"
        assert result.metadata["youtube_url"] == "https://youtu.be/FAKE_VIDEO_ID"

    def test_execute_uses_existing_metadata_if_present(self, tmp_path):
        video = tmp_path / "final.mp4"
        video.write_bytes(b"FAKE_MP4")

        ctx = make_context(tmp_path, final_video_path=video)
        ctx.metadata = {
            "title": "Custom Title",
            "description": "Custom desc",
            "tags": ["custom"],
            "category": "28",
            "privacy": "public",
        }

        provider = FakeUploaderProvider()
        module = UploaderModule(provider=provider)
        module.execute(ctx)

        req = provider.requests[0]
        assert req.title == "Custom Title"
        assert req.description == "Custom desc"

    def test_execute_raises_when_provider_unavailable(self, tmp_path):
        video = tmp_path / "final.mp4"
        video.write_bytes(b"FAKE_MP4")

        ctx = make_context(tmp_path, final_video_path=video)
        provider = FakeUploaderProvider(available=False)
        module = UploaderModule(provider=provider)
        with pytest.raises(RuntimeError, match="not available"):
            module.execute(ctx)

    def test_build_config_from_channel_config(self, tmp_path):
        video = tmp_path / "final.mp4"
        video.write_bytes(b"FAKE_MP4")

        ctx = make_context(
            tmp_path,
            final_video_path=video,
            uploader_config={
                "privacy": "public",
                "category": "28",
                "default_language": "de",
            },
        )
        module = UploaderModule()
        cfg = module._build_config(ctx)
        assert cfg.privacy == "public"
        assert cfg.category == "28"
        assert cfg.default_language == "de"
