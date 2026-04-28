"""Tests for the scriptwriter pipeline module."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.config import ChannelConfig
from src.pipeline.base import PipelineContext
from src.pipeline.scriptwriter.module import (
    ScriptwriterModule,
    get_provider,
    register_provider,
)
from src.pipeline.scriptwriter.providers import (
    ScriptRequest,
    ScriptResult,
    ScriptwriterProvider,
    build_system_prompt,
    build_user_prompt,
    parse_visual_cues,
)


# --- Fixtures ---


def make_context(
    topic: str = "Test Topic",
    keywords: list[str] | None = None,
    tmp_path: Path | None = None,
    scriptwriter_provider: str | None = "claude",
    scriptwriter_config: dict | None = None,
) -> PipelineContext:
    output = tmp_path or Path("/tmp/test-output")
    channel_config = ChannelConfig(
        channel_id="test-channel",
        channel_name="Test Channel",
        pipeline={
            "scriptwriter": scriptwriter_provider,
            "scriptwriter_config": scriptwriter_config
            or {
                "model": "claude-sonnet-4-6",
                "max_tokens": 500,
                "style_notes": "Test style.",
            },
            "voiceover": "edge-tts",
            "voiceover_config": {},
        },
    )
    return PipelineContext(
        channel_id="test-channel",
        video_id="test-video-001",
        topic=topic,
        keywords=keywords or ["test"],
        output_dir=output,
        channel_config=channel_config,
    )


class FakeScriptwriterProvider(ScriptwriterProvider):
    """Deterministic scriptwriter provider for testing."""

    def __init__(self, *, available: bool = True, script: str | None = None) -> None:
        self._available = available
        self._script = script or (
            "# Fake Title\n\n"
            "[VISUAL: opening shot of a robot]\n\n"
            "Hello and welcome.\n\n"
            "[VISUAL: cut to closing card]\n\n"
            "Thanks for watching."
        )
        self.last_request: ScriptRequest | None = None

    @property
    def name(self) -> str:
        return "fake-scriptwriter"

    def is_available(self) -> bool:
        return self._available

    def generate(self, request: ScriptRequest) -> ScriptResult:
        self.last_request = request
        return ScriptResult(
            script=self._script,
            visual_cues=parse_visual_cues(self._script),
        )


# --- Tests: parse_visual_cues ---


class TestParseVisualCues:
    def test_empty_string(self):
        assert parse_visual_cues("") == []

    def test_no_cues(self):
        assert parse_visual_cues("Just plain narration with no markers.") == []

    def test_single_cue(self):
        cues = parse_visual_cues("Hello [VISUAL: a red square] world.")
        assert cues == [{"index": 0, "description": "a red square"}]

    def test_multiple_cues_preserve_order(self):
        script = (
            "[VISUAL: first] some text [VISUAL: second] more text [VISUAL: third]"
        )
        cues = parse_visual_cues(script)
        assert [c["index"] for c in cues] == [0, 1, 2]
        assert [c["description"] for c in cues] == ["first", "second", "third"]

    def test_whitespace_around_description_is_stripped(self):
        cues = parse_visual_cues("[VISUAL:   lots of space   ]")
        assert cues == [{"index": 0, "description": "lots of space"}]

    def test_cue_with_colon_in_description(self):
        cues = parse_visual_cues("[VISUAL: title card: episode 1]")
        assert cues == [{"index": 0, "description": "title card: episode 1"}]


# --- Tests: Provider registry ---


class TestProviderRegistry:
    def test_register_and_get(self):
        register_provider("fake-scriptwriter", FakeScriptwriterProvider)
        provider = get_provider("fake-scriptwriter")
        assert provider.name == "fake-scriptwriter"

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown scriptwriter provider"):
            get_provider("nonexistent-provider")

    def test_claude_registered_by_default(self):
        provider = get_provider("claude")
        assert provider.name == "claude"

    def test_gemini_registered_by_default(self):
        provider = get_provider("gemini")
        assert provider.name == "gemini"


# --- Tests: ScriptwriterModule ---


class TestScriptwriterModule:
    def test_module_name(self):
        assert ScriptwriterModule().name == "scriptwriter"

    def test_validate_input_with_topic(self):
        ctx = make_context(topic="How rockets work")
        assert ScriptwriterModule().validate_input(ctx) is True

    def test_validate_input_empty_topic(self):
        ctx = make_context(topic="   ")
        assert ScriptwriterModule().validate_input(ctx) is False

    def test_validate_input_no_topic(self):
        ctx = make_context(topic="")
        assert ScriptwriterModule().validate_input(ctx) is False

    def test_execute_populates_script_and_cues(self, tmp_path: Path):
        ctx = make_context(topic="Rockets", tmp_path=tmp_path)
        provider = FakeScriptwriterProvider()
        module = ScriptwriterModule(provider=provider)

        result_ctx = module.execute(ctx)

        assert result_ctx.script is not None
        assert "# Fake Title" in result_ctx.script
        assert result_ctx.visual_cues is not None
        assert len(result_ctx.visual_cues) == 2
        assert result_ctx.visual_cues[0]["description"] == "opening shot of a robot"
        assert result_ctx.visual_cues[1]["description"] == "cut to closing card"

    def test_execute_persists_script_to_disk(self, tmp_path: Path):
        ctx = make_context(topic="Rockets", tmp_path=tmp_path)
        provider = FakeScriptwriterProvider()
        module = ScriptwriterModule(provider=provider)

        module.execute(ctx)

        script_path = tmp_path / ctx.video_id / "script.txt"
        assert script_path.exists()
        assert script_path.read_text(encoding="utf-8") == ctx.script
        # Full raw script must be kept verbatim, [VISUAL: ...] markers included.
        assert "[VISUAL:" in script_path.read_text(encoding="utf-8")

    def test_execute_passes_config_into_request(self, tmp_path: Path):
        ctx = make_context(
            topic="Black holes",
            keywords=["physics", "space"],
            tmp_path=tmp_path,
            scriptwriter_config={
                "model": "claude-opus-4-6",
                "max_tokens": 1234,
                "style_notes": "Cinematic tone.",
                "target_duration_seconds": 90,
            },
        )
        provider = FakeScriptwriterProvider()
        ScriptwriterModule(provider=provider).execute(ctx)

        req = provider.last_request
        assert req is not None
        assert req.topic == "Black holes"
        assert req.keywords == ["physics", "space"]
        assert req.model == "claude-opus-4-6"
        assert req.max_tokens == 1234
        assert req.style_notes == "Cinematic tone."
        assert req.target_duration_seconds == 90

    def test_execute_threads_sources_into_request(self, tmp_path: Path):
        ctx = make_context(topic="Gut-brain", tmp_path=tmp_path)
        ctx.sources = [
            {"title": "Paper A", "url": "https://example.com/a"},
            {"title": "Paper B", "url": "https://example.com/b"},
        ]
        provider = FakeScriptwriterProvider()
        ScriptwriterModule(provider=provider).execute(ctx)

        req = provider.last_request
        assert req is not None
        assert req.sources == [
            {"title": "Paper A", "url": "https://example.com/a"},
            {"title": "Paper B", "url": "https://example.com/b"},
        ]

    def test_execute_with_no_sources_passes_empty_list(self, tmp_path: Path):
        ctx = make_context(topic="T", tmp_path=tmp_path)
        provider = FakeScriptwriterProvider()
        ScriptwriterModule(provider=provider).execute(ctx)

        assert provider.last_request is not None
        assert provider.last_request.sources == []

    def test_execute_raises_when_provider_unavailable(self, tmp_path: Path):
        ctx = make_context(topic="Rockets", tmp_path=tmp_path)
        provider = FakeScriptwriterProvider(available=False)
        module = ScriptwriterModule(provider=provider)

        with pytest.raises(RuntimeError, match="is not available"):
            module.execute(ctx)

    def test_execute_raises_when_no_provider_configured(self, tmp_path: Path):
        ctx = make_context(
            topic="Rockets", tmp_path=tmp_path, scriptwriter_provider=None
        )
        module = ScriptwriterModule()

        with pytest.raises(ValueError, match="No scriptwriter provider configured"):
            module.execute(ctx)


# --- Tests: Shared prompt builders ---


class TestPromptBuilders:
    def test_system_prompt_includes_style_notes(self):
        request = ScriptRequest(
            topic="any",
            style_notes="Casual, witty, use analogies.",
        )
        prompt = build_system_prompt(request)
        assert "Casual, witty, use analogies." in prompt
        assert "Channel style guide:" in prompt

    def test_system_prompt_without_style_notes(self):
        prompt = build_system_prompt(ScriptRequest(topic="any"))
        assert "Channel style guide:" not in prompt

    def test_system_prompt_target_duration_converts_to_words(self):
        # 90s * 150 wpm / 60 = 225 words
        request = ScriptRequest(topic="any", target_duration_seconds=90)
        prompt = build_system_prompt(request)
        assert "90 seconds" in prompt
        assert "225 spoken words" in prompt

    def test_system_prompt_without_duration_omits_target(self):
        prompt = build_system_prompt(ScriptRequest(topic="any"))
        assert "spoken words" not in prompt

    def test_system_prompt_mentions_visual_format(self):
        prompt = build_system_prompt(ScriptRequest(topic="any"))
        assert "[VISUAL: description]" in prompt

    def test_user_prompt_includes_topic_and_keywords(self):
        request = ScriptRequest(
            topic="Rockets",
            keywords=["physics", "space", "nasa"],
        )
        prompt = build_user_prompt(request)
        assert "Topic: Rockets" in prompt
        assert "Keywords: physics, space, nasa" in prompt

    def test_user_prompt_omits_keywords_when_empty(self):
        prompt = build_user_prompt(ScriptRequest(topic="Rockets"))
        assert "Topic: Rockets" in prompt
        assert "Keywords:" not in prompt

    def test_user_prompt_includes_sources_section_when_provided(self):
        request = ScriptRequest(
            topic="Gut-brain axis",
            sources=[
                {"title": "Mind Remake 2026", "url": "https://example.com/a"},
                {"title": "Live Science 2026", "url": "https://example.com/b"},
            ],
        )
        prompt = build_user_prompt(request)
        assert "Reference material" in prompt
        assert "Mind Remake 2026 — https://example.com/a" in prompt
        assert "Live Science 2026 — https://example.com/b" in prompt
        # Channel guidance: sources are background context, not narrated URLs.
        assert "do not list these URLs in the narration" in prompt

    def test_user_prompt_omits_sources_section_when_empty(self):
        prompt = build_user_prompt(ScriptRequest(topic="Rockets"))
        assert "Reference material" not in prompt

    def test_user_prompt_handles_missing_url(self):
        request = ScriptRequest(
            topic="T",
            sources=[{"title": "Headline only"}],
        )
        prompt = build_user_prompt(request)
        assert "- Headline only" in prompt
        # No trailing em-dash when URL is absent.
        assert "Headline only — " not in prompt


# --- Tests: GeminiProvider retry behavior ---


class _FakeGeminiResponse:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeGeminiModels:
    def __init__(self, side_effects: list) -> None:
        self._side_effects = list(side_effects)
        self.call_count = 0

    def generate_content(self, *, model, contents, config):
        self.call_count += 1
        effect = self._side_effects.pop(0)
        if isinstance(effect, Exception):
            raise effect
        return effect


class _FakeGeminiClient:
    def __init__(self, side_effects: list) -> None:
        self.models = _FakeGeminiModels(side_effects)


class TestGeminiProviderRetry:
    def _patch(self, monkeypatch, side_effects, sleeps):
        from google.genai import errors as genai_errors  # noqa: F401 — ensure importable

        from src.pipeline.scriptwriter import gemini_provider as gp

        fake_client = _FakeGeminiClient(side_effects)

        class _FakeGenaiModule:
            @staticmethod
            def Client(**_kwargs):
                return fake_client

        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        # Replace `from google import genai` inside generate() with our fake module.
        import google

        monkeypatch.setattr(google, "genai", _FakeGenaiModule, raising=False)
        monkeypatch.setattr(gp.time, "sleep", lambda d: sleeps.append(d))
        return fake_client

    def test_retries_on_503_then_succeeds(self, monkeypatch):
        from google.genai import errors as genai_errors

        from src.pipeline.scriptwriter.gemini_provider import GeminiProvider
        from src.pipeline.scriptwriter.providers import ScriptRequest

        sleeps: list[float] = []
        script_text = "# Hello\n[VISUAL: a scene]\nNarration."
        side_effects = [
            genai_errors.ServerError(503, {"error": {"message": "busy"}}, None),
            genai_errors.ServerError(503, {"error": {"message": "busy"}}, None),
            _FakeGeminiResponse(script_text),
        ]
        fake_client = self._patch(monkeypatch, side_effects, sleeps)

        result = GeminiProvider().generate(ScriptRequest(topic="T"))

        assert fake_client.models.call_count == 3
        assert sleeps == [1.0, 2.0]
        assert result.script == script_text

    def test_gives_up_after_max_retries(self, monkeypatch):
        from google.genai import errors as genai_errors

        from src.pipeline.scriptwriter.gemini_provider import GeminiProvider
        from src.pipeline.scriptwriter.providers import ScriptRequest

        sleeps: list[float] = []
        err = genai_errors.ServerError(503, {"error": {"message": "busy"}}, None)
        fake_client = self._patch(monkeypatch, [err, err, err], sleeps)

        with pytest.raises(genai_errors.ServerError):
            GeminiProvider().generate(ScriptRequest(topic="T"))

        assert fake_client.models.call_count == 3
        assert sleeps == [1.0, 2.0]

    def test_non_retryable_error_propagates_immediately(self, monkeypatch):
        from google.genai import errors as genai_errors

        from src.pipeline.scriptwriter.gemini_provider import GeminiProvider
        from src.pipeline.scriptwriter.providers import ScriptRequest

        sleeps: list[float] = []
        # 400 is a ClientError, not a ServerError, and not 429 → should not retry.
        err = genai_errors.ClientError(400, {"error": {"message": "bad"}}, None)
        fake_client = self._patch(monkeypatch, [err], sleeps)

        with pytest.raises(genai_errors.ClientError):
            GeminiProvider().generate(ScriptRequest(topic="T"))

        assert fake_client.models.call_count == 1
        assert sleeps == []
