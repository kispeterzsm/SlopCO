"""Tests for src/cli.py."""

from __future__ import annotations

import pytest

from src.cli import _build_parser, _load_sources, _parse_keywords, _parse_only, main
from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.runner import register_module


def _restore_default_modules() -> None:
    """Re-register the real pipeline modules. Call in a finally block
    after any test that swaps them out with stubs so registry state does
    not leak into sibling tests."""
    from src.pipeline.editor.module import EditorModule
    from src.pipeline.scriptwriter.module import ScriptwriterModule
    from src.pipeline.visuals.module import VisualsModule
    from src.pipeline.voiceover.module import VoiceoverModule

    register_module("scriptwriter", ScriptwriterModule)
    register_module("voiceover", VoiceoverModule)
    register_module("visuals", VisualsModule)
    register_module("editor", EditorModule)


class TestParseKeywords:
    def test_none_returns_empty(self):
        assert _parse_keywords(None) == []

    def test_empty_string_returns_empty(self):
        # "".split(",") returns [""] — helper must filter it out.
        assert _parse_keywords("") == []

    def test_csv_returns_list(self):
        assert _parse_keywords("a,b,c") == ["a", "b", "c"]

    def test_strips_whitespace_and_blanks(self):
        assert _parse_keywords(" a , ,b ,  ,c") == ["a", "b", "c"]


class TestParseOnly:
    def test_none_returns_none(self):
        assert _parse_only(None) is None

    def test_empty_returns_none(self):
        assert _parse_only("") is None

    def test_csv_returns_list(self):
        assert _parse_only("scriptwriter,voiceover") == ["scriptwriter", "voiceover"]

    def test_all_blank_returns_none(self):
        assert _parse_only(" , , ") is None


class TestLoadSources:
    def test_none_returns_none(self):
        assert _load_sources(None) is None

    def test_empty_string_returns_none(self):
        assert _load_sources("") is None

    def test_loads_valid_json(self, tmp_path):
        path = tmp_path / "sources.json"
        path.write_text(
            '[{"title": "A", "url": "https://x"}, {"title": "B", "url": "https://y"}]'
        )
        result = _load_sources(str(path))
        assert result == [
            {"title": "A", "url": "https://x"},
            {"title": "B", "url": "https://y"},
        ]

    def test_strips_whitespace(self, tmp_path):
        path = tmp_path / "sources.json"
        path.write_text('[{"title": "  A  ", "url": "  https://x  "}]')
        assert _load_sources(str(path)) == [{"title": "A", "url": "https://x"}]

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(ValueError, match="not found"):
            _load_sources(str(tmp_path / "nope.json"))

    def test_malformed_json_raises(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("{not json")
        with pytest.raises(ValueError, match="not valid JSON"):
            _load_sources(str(path))

    def test_non_array_root_raises(self, tmp_path):
        path = tmp_path / "obj.json"
        path.write_text('{"title": "A"}')
        with pytest.raises(ValueError, match="JSON array"):
            _load_sources(str(path))

    def test_missing_title_raises(self, tmp_path):
        path = tmp_path / "no_title.json"
        path.write_text('[{"url": "https://x"}]')
        with pytest.raises(ValueError, match="'title'"):
            _load_sources(str(path))

    def test_empty_title_raises(self, tmp_path):
        path = tmp_path / "blank_title.json"
        path.write_text('[{"title": "  ", "url": "https://x"}]')
        with pytest.raises(ValueError, match="'title'"):
            _load_sources(str(path))

    def test_missing_url_raises(self, tmp_path):
        path = tmp_path / "no_url.json"
        path.write_text('[{"title": "A"}]')
        with pytest.raises(ValueError, match="'url'"):
            _load_sources(str(path))


class TestParser:
    def test_requires_topic_and_channel(self):
        parser = _build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["pipeline", "run"])

    def test_missing_subcommand_raises(self):
        parser = _build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args([])

    def test_parses_happy_path(self):
        parser = _build_parser()
        args = parser.parse_args(
            [
                "pipeline",
                "run",
                "--topic",
                "hello",
                "--channel",
                "test-channel",
                "--keywords",
                "a,b",
                "--only",
                "scriptwriter",
            ]
        )
        assert args.command == "pipeline"
        assert args.pipeline_command == "run"
        assert args.topic == "hello"
        assert args.channel == "test-channel"
        assert args.keywords == "a,b"
        assert args.only == "scriptwriter"


class TestCLI:
    def test_unknown_channel_exits_2(self, capsys):
        rc = main(
            [
                "pipeline",
                "run",
                "--topic",
                "x",
                "--channel",
                "does-not-exist-xyz",
            ]
        )
        assert rc == 2
        err = capsys.readouterr().err
        assert "not found" in err.lower()

    def test_runs_pipeline_with_only_flag(self, capsys):
        called: list[str] = []

        class CliStub(PipelineModule):
            @property
            def name(self) -> str:
                return "cli-stub"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                called.append("cli-stub")
                context.metadata["cli_ran"] = True
                return context

        register_module("cli-stub", CliStub)
        try:
            rc = main(
                [
                    "pipeline",
                    "run",
                    "--topic",
                    "smoke",
                    "--channel",
                    "test-channel",
                    "--only",
                    "cli-stub",
                ]
            )
            assert rc == 0
            assert called == ["cli-stub"]
            out = capsys.readouterr().out
            assert "test-channel" in out
            assert "cli-stub" in out
            assert "done" in out
        finally:
            _restore_default_modules()

    def test_auto_resolves_when_only_not_given(self, capsys):
        """Without --only, the CLI should auto-resolve modules from the
        test-channel config. Source of truth for the expected list:
        03-Channels/test-channel/Channel Config.md — currently resolves
        to [scriptwriter, voiceover, visuals, editor]."""
        called: list[str] = []

        def _stub(module_name: str) -> type[PipelineModule]:
            class Stub(PipelineModule):
                @property
                def name(self) -> str:
                    return module_name

                def validate_input(self, context: PipelineContext) -> bool:
                    return True

                def execute(self, context: PipelineContext) -> PipelineContext:
                    called.append(module_name)
                    return context

            Stub.__name__ = f"Stub_{module_name}"
            return Stub

        register_module("scriptwriter", _stub("scriptwriter"))
        register_module("voiceover", _stub("voiceover"))
        register_module("visuals", _stub("visuals"))
        register_module("editor", _stub("editor"))
        register_module("thumbnail", _stub("thumbnail"))
        try:
            rc = main(
                [
                    "pipeline",
                    "run",
                    "--topic",
                    "full flow",
                    "--channel",
                    "test-channel",
                ]
            )
            assert rc == 0
            assert called == ["scriptwriter", "voiceover", "visuals", "editor", "thumbnail"]
            out = capsys.readouterr().out
            assert "from config" in out
        finally:
            _restore_default_modules()

    def test_run_threads_sources_into_context(self, tmp_path, capsys):
        sources_path = tmp_path / "sources.json"
        sources_path.write_text(
            '[{"title": "Paper A", "url": "https://example.com/a"}]'
        )

        captured: dict = {}

        class Capture(PipelineModule):
            @property
            def name(self) -> str:
                return "cli-capture"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                captured["sources"] = context.sources
                return context

        register_module("cli-capture", Capture)
        try:
            rc = main(
                [
                    "pipeline",
                    "run",
                    "--topic",
                    "t",
                    "--channel",
                    "test-channel",
                    "--only",
                    "cli-capture",
                    "--sources",
                    str(sources_path),
                ]
            )
            assert rc == 0
            assert captured["sources"] == [
                {"title": "Paper A", "url": "https://example.com/a"}
            ]
            out = capsys.readouterr().out
            assert "1 loaded" in out
        finally:
            _restore_default_modules()

    def test_malformed_sources_exits_2(self, tmp_path, capsys):
        sources_path = tmp_path / "bad.json"
        sources_path.write_text("not json")

        rc = main(
            [
                "pipeline",
                "run",
                "--topic",
                "t",
                "--channel",
                "test-channel",
                "--sources",
                str(sources_path),
            ]
        )
        assert rc == 2
        err = capsys.readouterr().err
        assert "not valid JSON" in err

    def test_provider_unavailable_exits_3(self, capsys):
        class Unavailable(PipelineModule):
            @property
            def name(self) -> str:
                return "cli-unavailable"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                raise RuntimeError(
                    "Scriptwriter provider 'fake' is not available. Missing FAKE_KEY"
                )

        register_module("cli-unavailable", Unavailable)
        try:
            rc = main(
                [
                    "pipeline",
                    "run",
                    "--topic",
                    "t",
                    "--channel",
                    "test-channel",
                    "--only",
                    "cli-unavailable",
                ]
            )
            assert rc == 3
            err = capsys.readouterr().err
            assert "Skipping" in err
        finally:
            _restore_default_modules()

    def test_generic_runtime_error_exits_1(self, capsys):
        class Boom(PipelineModule):
            @property
            def name(self) -> str:
                return "cli-boom"

            def validate_input(self, context: PipelineContext) -> bool:
                return True

            def execute(self, context: PipelineContext) -> PipelineContext:
                raise RuntimeError("unexpected explosion")

        register_module("cli-boom", Boom)
        try:
            rc = main(
                [
                    "pipeline",
                    "run",
                    "--topic",
                    "t",
                    "--channel",
                    "test-channel",
                    "--only",
                    "cli-boom",
                ]
            )
            assert rc == 1
            err = capsys.readouterr().err
            assert "unexpected explosion" in err
        finally:
            _restore_default_modules()
