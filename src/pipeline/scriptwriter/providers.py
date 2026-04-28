"""Scriptwriter provider abstraction layer."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

WORDS_PER_MINUTE = 150


@dataclass
class ScriptRequest:
    """Input payload for a scriptwriter provider."""

    topic: str
    keywords: list[str] = field(default_factory=list)
    style_notes: str = ""
    model: str = "claude-sonnet-4-6"
    max_tokens: int = 4000
    target_duration_seconds: int | None = None
    sources: list[dict] = field(default_factory=list)


@dataclass
class ScriptResult:
    """Output from a scriptwriter provider."""

    script: str
    visual_cues: list[dict]


class ScriptwriterProvider(ABC):
    """Interface all scriptwriter providers must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g., 'claude', 'openai')."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this provider can run (credentials present, deps installed)."""
        ...

    @abstractmethod
    def generate(self, request: ScriptRequest) -> ScriptResult:
        """Generate a script from the given request.

        Args:
            request: Topic, style notes, and generation parameters.

        Returns:
            ScriptResult with the generated script and parsed visual cues.
        """
        ...


_VISUAL_CUE_RE = re.compile(r"\[VISUAL:\s*([^\]]*)\]")


def parse_visual_cues(script: str) -> list[dict]:
    """Extract `[VISUAL: ...]` markers from a script in document order.

    Returns a list of dicts with `index` (order in the script, starting at 0)
    and `description` (the text inside the marker, stripped).
    """
    cues: list[dict] = []
    for i, match in enumerate(_VISUAL_CUE_RE.finditer(script)):
        cues.append({"index": i, "description": match.group(1).strip()})
    return cues


def build_system_prompt(request: ScriptRequest) -> str:
    """Compose the shared system prompt from channel style + quality rules.

    Used by all scriptwriter providers so prompts stay consistent across models.
    """
    lines = [
        "You are a scriptwriter for a faceless YouTube channel.",
        "Write a script in markdown suitable for a voiceover + b-roll video.",
        "",
        "Format rules:",
        "- Start with a single # H1 title.",
        "- Write in natural, conversational prose — it will be read aloud.",
        "- Insert visual cues on their own lines in the exact form `[VISUAL: description]`.",
        "- Place at least one [VISUAL: ...] cue every ~30 seconds of spoken content.",
        "- Open with a hook in the first 30 seconds. End with a short call-to-action.",
        "- Do not use bullet lists, tables, or code fences in the narration.",
    ]

    if request.target_duration_seconds:
        target_words = round(request.target_duration_seconds * WORDS_PER_MINUTE / 60)
        lines.append(
            f"- Target length: about {request.target_duration_seconds} seconds "
            f"(~{target_words} spoken words)."
        )

    if request.style_notes:
        lines.append("")
        lines.append("Channel style guide:")
        lines.append(request.style_notes)

    return "\n".join(lines)


def build_user_prompt(request: ScriptRequest) -> str:
    """Compose the shared user turn from topic + keywords + reference material."""
    parts = [f"Topic: {request.topic}"]
    if request.keywords:
        parts.append("Keywords: " + ", ".join(request.keywords))
    if request.sources:
        parts.append("")
        parts.append(
            "Reference material (use as background context to ground the script "
            "in real research; do not list these URLs in the narration):"
        )
        for src in request.sources:
            title = (src.get("title") or "Untitled").strip()
            url = (src.get("url") or "").strip()
            parts.append(f"- {title} — {url}" if url else f"- {title}")
    parts.append("")
    parts.append("Write the full script now.")
    return "\n".join(parts)
