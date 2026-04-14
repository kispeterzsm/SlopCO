"""Claude-based scriptwriter provider."""

from __future__ import annotations

import logging
import os

from src.pipeline.scriptwriter.providers import (
    ScriptRequest,
    ScriptResult,
    ScriptwriterProvider,
    build_system_prompt,
    build_user_prompt,
    parse_visual_cues,
)

logger = logging.getLogger(__name__)


class ClaudeProvider(ScriptwriterProvider):
    """Generates scripts by calling the Anthropic Claude API."""

    @property
    def name(self) -> str:
        return "claude"

    def is_available(self) -> bool:
        return bool(os.getenv("ANTHROPIC_API_KEY"))

    def generate(self, request: ScriptRequest) -> ScriptResult:
        """Call Claude and return the parsed script + visual cues."""
        import anthropic

        system_prompt = build_system_prompt(request)
        user_prompt = build_user_prompt(request)

        logger.info(
            "Calling Claude (model=%s, max_tokens=%d) for topic: %s",
            request.model,
            request.max_tokens,
            request.topic,
        )

        client = anthropic.Anthropic()
        response = client.messages.create(
            model=request.model,
            max_tokens=request.max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        script = _extract_text(response)
        if not script.strip():
            raise RuntimeError("Claude returned no text content")

        cues = parse_visual_cues(script)
        return ScriptResult(script=script, visual_cues=cues)


def _extract_text(response) -> str:
    """Pull concatenated text out of an Anthropic Message response."""
    chunks: list[str] = []
    for block in getattr(response, "content", []) or []:
        text = getattr(block, "text", None)
        if text:
            chunks.append(text)
    return "".join(chunks)
