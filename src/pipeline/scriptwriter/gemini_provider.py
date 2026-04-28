"""Gemini-based scriptwriter provider (free tier friendly)."""

from __future__ import annotations

import logging
import os
import time

from src.pipeline.scriptwriter.providers import (
    ScriptRequest,
    ScriptResult,
    ScriptwriterProvider,
    build_system_prompt,
    build_user_prompt,
    parse_visual_cues,
)

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_RETRY_BACKOFF_BASE = 1.0  # seconds


class GeminiProvider(ScriptwriterProvider):
    """Generates scripts by calling the Google Gemini API via google-genai."""

    @property
    def name(self) -> str:
        return "gemini"

    def is_available(self) -> bool:
        return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))

    def generate(self, request: ScriptRequest) -> ScriptResult:
        """Call Gemini and return the parsed script + visual cues."""
        from google import genai
        from google.genai import errors as genai_errors
        from google.genai import types

        system_prompt = build_system_prompt(request)
        user_prompt = build_user_prompt(request)

        logger.info(
            "Calling Gemini (model=%s, max_tokens=%d) for topic: %s",
            request.model,
            request.max_tokens,
            request.topic,
        )

        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        client = genai.Client(api_key=api_key)
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            max_output_tokens=request.max_tokens,
            # Gemini 2.5 thinking tokens count against max_output_tokens
            # and tend to crowd out actual output for a scriptwriter.
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )

        response = None
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                response = client.models.generate_content(
                    model=request.model,
                    contents=user_prompt,
                    config=config,
                )
                break
            except genai_errors.APIError as exc:
                retryable = isinstance(exc, genai_errors.ServerError) or (
                    getattr(exc, "code", None) == 429
                )
                if not retryable:
                    raise
                if attempt >= _MAX_RETRIES:
                    logger.error(
                        "Gemini: %s after %d attempts, giving up",
                        exc,
                        _MAX_RETRIES,
                    )
                    raise
                delay = _RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                logger.warning(
                    "Gemini: %s (attempt %d/%d), retrying in %.1fs",
                    exc,
                    attempt,
                    _MAX_RETRIES,
                    delay,
                )
                time.sleep(delay)

        script = getattr(response, "text", None) or ""
        if not script.strip():
            raise RuntimeError("Gemini returned no text content")

        cues = parse_visual_cues(script)
        return ScriptResult(script=script, visual_cues=cues)
