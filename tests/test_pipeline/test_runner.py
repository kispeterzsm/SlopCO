"""Tests for src/pipeline/runner.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.runner import (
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
        assert runner.channel_config["pipeline"]["voiceover"] == "edge-tts"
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

    def test_run_invokes_module(self, tmp_path: Path):
        register_module("fake-runner", FakeModule)
        runner = PipelineRunner(channel_id="test-channel", output_dir=tmp_path)
        ctx = runner.build_context(topic="t", keywords=[], script="s")

        result = runner.run(["fake-runner"], ctx)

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
            runner.run(["rejector"], ctx)
