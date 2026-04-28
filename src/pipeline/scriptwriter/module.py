"""Scriptwriter pipeline module — generates a script from topic + channel style."""

from __future__ import annotations

import logging

from src.pipeline.base import PipelineContext, PipelineModule
from src.pipeline.scriptwriter.providers import (
    ScriptRequest,
    ScriptwriterProvider,
)

logger = logging.getLogger(__name__)

# Provider registry — maps config names to classes
_PROVIDERS: dict[str, type[ScriptwriterProvider]] = {}


def register_provider(name: str, cls: type[ScriptwriterProvider]) -> None:
    """Register a scriptwriter provider by name."""
    _PROVIDERS[name] = cls


def get_provider(name: str) -> ScriptwriterProvider:
    """Instantiate a registered scriptwriter provider."""
    if name not in _PROVIDERS:
        available = ", ".join(_PROVIDERS.keys()) or "(none)"
        raise ValueError(
            f"Unknown scriptwriter provider '{name}'. Available: {available}"
        )
    return _PROVIDERS[name]()


def _register_defaults() -> None:
    """Register built-in providers."""
    from src.pipeline.scriptwriter.claude_provider import ClaudeProvider
    from src.pipeline.scriptwriter.gemini_provider import GeminiProvider
    register_provider("claude", ClaudeProvider)
    register_provider("gemini", GeminiProvider)


_register_defaults()


class ScriptwriterModule(PipelineModule):
    """Pipeline module that generates a script from a topic.

    Reads topic, keywords, and scriptwriter_config from the context, calls
    the configured provider, and writes `script` and `visual_cues` back
    onto the context.
    """

    def __init__(self, provider: ScriptwriterProvider | None = None) -> None:
        self._provider = provider

    @property
    def name(self) -> str:
        return "scriptwriter"

    def validate_input(self, context: PipelineContext) -> bool:
        """Topic must be present and non-empty."""
        return bool(context.topic and context.topic.strip())

    def execute(self, context: PipelineContext) -> PipelineContext:
        """Generate the script and attach it to the context."""
        provider = self._resolve_provider(context)

        if not provider.is_available():
            raise RuntimeError(
                f"Scriptwriter provider '{provider.name}' is not available. "
                "Check credentials (e.g., ANTHROPIC_API_KEY) and dependencies."
            )

        request = self._build_request(context)

        logger.info("Running scriptwriter with provider '%s'", provider.name)
        result = provider.generate(request)

        context.script = result.script
        context.visual_cues = result.visual_cues

        script_path = context.output_dir / context.video_id / "script.txt"
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text(result.script, encoding="utf-8")

        logger.info(
            "Scriptwriter complete: %d chars, %d visual cues (saved to %s)",
            len(result.script),
            len(result.visual_cues),
            script_path,
        )
        return context

    def _resolve_provider(self, context: PipelineContext) -> ScriptwriterProvider:
        """Get provider from explicit init, or from channel config."""
        if self._provider is not None:
            return self._provider

        provider_name = context.channel_config.pipeline.scriptwriter
        if not provider_name:
            raise ValueError(
                "No scriptwriter provider configured on channel "
                f"'{context.channel_id}'"
            )
        return get_provider(provider_name)

    def _build_request(self, context: PipelineContext) -> ScriptRequest:
        """Translate channel config + context into a ScriptRequest."""
        sw_config = context.channel_config.pipeline.scriptwriter_config

        return ScriptRequest(
            topic=context.topic,
            keywords=list(context.keywords),
            style_notes=sw_config.get("style_notes", ""),
            model=sw_config.get("model", "claude-sonnet-4-6"),
            max_tokens=int(sw_config.get("max_tokens", 4000)),
            target_duration_seconds=sw_config.get("target_duration_seconds"),
            sources=list(context.sources or []),
        )
