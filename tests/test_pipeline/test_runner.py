"""Tests for src/pipeline/runner.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.runner import (
    PIPELINE_ORDER,
    PipelineRunner,
    get_module,
    register_module,
)


class FakeModule(PipelineModule):
    """Tags the context metadata so tests can see it ran."""

    @property
    def name(self) -> str:
        return "fake"

    def validate_input(self, context: PipelineContext) -> bool:
        return True

    def execute(self, context: PipelineContext) -> PipelineContext:
        context.metadata["fake_ran"] = True
        return context


class TestRegistry:
    def test_register_and_get(self):
        register_module("fake-test", FakeModule)
        module = get_module("fake-test")
        assert isinstance(module, FakeModule)
        assert module.name == "fake"

    def test_unknown_module_raises(self):
        with pytest.raises(ValueError, match="Unknown pipeline module"):
            get_module("nonexistent-xyz")

    def test_voiceover_registered_by_default(self):
        module = get_module("voiceover")
        assert module.name == "voiceover"


class TestPipelineRunner:
    def test_loads_test_channel_config(self):
        runner = PipelineRunner(channel_id="test-channel")
        assert runner.channel_id == "test-channel"
        assert runner.channel_config.pipeline.voiceover == "edge-tts"
        assert runner.output_dir.name == "test-channel"

    def test_build_context(self):
        runner = PipelineRunner(channel_id="test-channel")
        ctx = runner.build_context(
            topic="hello",
            keywords=["a", "b"],
            script="some script",
        )
        assert ctx.channel_id == "test-channel"
        assert ctx.topic == "hello"
        assert ctx.keywords == ["a", "b"]
        assert ctx.script == "some script"
        assert ctx.video_id  # auto-generated
        assert ctx.output_dir == runner.output_dir
        assert ctx.sources is None

    def test_build_context_threads_sources(self):
        runner = PipelineRunner(channel_id="test-channel")
        sources = [{"title": "A", "url": "https://x"}]
        ctx = runner.build_context(topic="t", keywords=[], sources=sources)
        assert ctx.sources == sources

    def test_run_invokes_module(self, tmp_path: Path):
        register_module("fake-runner", FakeModule)
        runner = PipelineRunner(channel_id="test-channel", output_dir=tmp_path)
        ctx = runner.build_context(topic="t", keywords=[], script="s")

        result = runner.run(ctx, ["fake-runner"])

        assert result.metadata.get("fake_ran") is True

    def test_run_validate_failure_raises(self, tmp_path: Path):
        class RejectingModule(PipelineModule):
            @property
            def name(self) -> str:
                return "reject"

            def validate_input(self, context: PipelineContext) -> bool:
                return False

            def execute(self, context: PipelineContext) -> PipelineContext:
                return context

        register_module("rejector", RejectingModule)
        runner = PipelineRunner(channel_id="test-channel", output_dir=tmp_path)
        ctx = runner.build_context(topic="t", keywords=[], script="s")

        with pytest.raises(ValueError, match="validate_input failed"):
            runner.run(ctx, ["rejector"])


class TestResolveModules:
    def test_pipeline_order_constant(self):
        assert PIPELINE_ORDER[0] == "scriptwriter"
        assert "voiceover" in PIPELINE_ORDER
        assert "clips" in PIPELINE_ORDER
        assert PIPELINE_ORDER.index("clips") > PIPELINE_ORDER.index("voiceover")
        assert PIPELINE_ORDER.index("clips") < PIPELINE_ORDER.index("editor")
        assert PIPELINE_ORDER[-1] == "uploader"

    def test_compilation_channel_resolves_clips_only(self):
        runner = PipelineRunner(channel_id="funny-cats-compilation")
        resolved = runner.resolve_modules()
        # scriptwriter/voiceover/visuals all set to "none" → skipped.
        assert resolved == ["clips", "editor", "thumbnail", "uploader"]

    def test_resolve_test_channel_returns_registered_steps(self):
        runner = PipelineRunner(channel_id="test-channel")
        resolved = runner.resolve_modules()
        # test-channel configures scriptwriter/voiceover/visuals/editor/thumbnail.
        # uploader="none" is silently skipped.
        assert resolved == ["scriptwriter", "voiceover", "visuals", "editor", "thumbnail"]

    def test_resolve_skips_none_providers(self):
        runner = PipelineRunner(channel_id="test-channel")
        # uploader is "none" in test-channel config — must not warn or resolve
        assert "uploader" not in runner.resolve_modules()

    def test_run_without_explicit_module_list(self, tmp_path: Path):
        runner = PipelineRunner(channel_id="test-channel", output_dir=tmp_path)
        ctx = runner.build_context(topic="t", keywords=[], script="s")

        # No module_names arg — should auto-resolve all registered steps.
        # Stub them so we don't call real providers.
        called: list[str] = []

        class StubScriptwriter(PipelineModule):
            @property
            def name(self) -> str:
                return "scriptwriter"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                called.append("scriptwriter")
                return context

        class StubVoiceover(PipelineModule):
            @property
            def name(self) -> str:
                return "voiceover"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                called.append("voiceover")
                return context

        class StubVisuals(PipelineModule):
            @property
            def name(self) -> str:
                return "visuals"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                called.append("visuals")
                return context

        class StubEditor(PipelineModule):
            @property
            def name(self) -> str:
                return "editor"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                called.append("editor")
                return context

        class StubThumbnail(PipelineModule):
            @property
            def name(self) -> str:
                return "thumbnail"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                called.append("thumbnail")
                return context

        register_module("scriptwriter", StubScriptwriter)
        register_module("voiceover", StubVoiceover)
        register_module("visuals", StubVisuals)
        register_module("editor", StubEditor)
        register_module("thumbnail", StubThumbnail)
        try:
            runner.run(ctx)
            assert called == ["scriptwriter", "voiceover", "visuals", "editor", "thumbnail"]
        finally:
            from src.pipeline.editor.module import EditorModule
            from src.pipeline.scriptwriter.module import ScriptwriterModule
            from src.pipeline.thumbnail.module import ThumbnailModule
            from src.pipeline.uploader.module import UploaderModule
            from src.pipeline.visuals.module import VisualsModule
            from src.pipeline.voiceover.module import VoiceoverModule
            register_module("scriptwriter", ScriptwriterModule)
            register_module("voiceover", VoiceoverModule)
            register_module("visuals", VisualsModule)
            register_module("editor", EditorModule)
            register_module("thumbnail", ThumbnailModule)
            register_module("uploader", UploaderModule)
