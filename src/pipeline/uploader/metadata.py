"""Metadata generation utilities for YouTube uploads.

Builds title, description, and tags from PipelineContext data.
Called by the uploader module before upload — not a pipeline module itself.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from src.core.config import default_vault_root
from src.core.vault import read_note

logger = logging.getLogger(__name__)

_VISUAL_CUE_RE = re.compile(r"\[VISUAL:\s*[^\]]*\]")

# YouTube limits
_MAX_TITLE_LENGTH = 100
_MAX_DESCRIPTION_LENGTH = 5000
_MAX_TAGS_LENGTH = 500


def generate_metadata(context: "PipelineContext") -> dict:
    """Build upload metadata from pipeline context.

    Returns a dict with keys: title, description, tags, category, privacy.
    """
    from src.pipeline.base import PipelineContext

    uploader_config = context.channel_config.pipeline.uploader_config or {}

    title = _build_title(context.topic, context.script)
    affiliate_block = load_affiliate_links(
        context.channel_id, default_vault_root()
    )
    summary = _extract_summary(context.script) if context.script else context.topic
    boilerplate = uploader_config.get("description_boilerplate", "")
    description = build_description(summary, affiliate_block, boilerplate)

    default_tags = uploader_config.get("default_tags", [])
    if isinstance(default_tags, str):
        default_tags = [t.strip() for t in default_tags.split(",") if t.strip()]
    tags = build_tags(context.keywords, default_tags)

    category = str(uploader_config.get("category", "22"))
    privacy = str(uploader_config.get("privacy", "private"))

    return {
        "title": title,
        "description": description,
        "tags": tags,
        "category": category,
        "privacy": privacy,
    }


def load_affiliate_links(channel_id: str, vault_root: Path | None = None) -> str:
    """Read the Description Template Block from a channel's Affiliate Links.md.

    Returns the template text, or an empty string if the file or block is missing.
    """
    vault = vault_root or default_vault_root()
    path = vault / "03-Channels" / channel_id / "Affiliate Links.md"
    if not path.exists():
        return ""

    try:
        _frontmatter, body = read_note(path)
    except Exception:
        logger.warning("Failed to read affiliate links from %s", path)
        return ""

    return _extract_fenced_block(body)


def build_description(
    summary: str,
    affiliate_block: str = "",
    boilerplate: str = "",
) -> str:
    """Assemble a YouTube description from parts."""
    parts = [summary.strip()]

    if affiliate_block.strip():
        parts.append("---")
        parts.append(affiliate_block.strip())

    if boilerplate.strip():
        parts.append("---")
        parts.append(boilerplate.strip())

    description = "\n\n".join(parts)

    if len(description) > _MAX_DESCRIPTION_LENGTH:
        description = description[:_MAX_DESCRIPTION_LENGTH - 3] + "..."

    return description


def build_tags(keywords: list[str], default_tags: list[str] | None = None) -> list[str]:
    """Merge keyword and default tags, deduplicate, respect 500-char limit."""
    seen: set[str] = set()
    tags: list[str] = []

    for tag in (keywords or []) + (default_tags or []):
        tag_clean = tag.strip().lower()
        if tag_clean and tag_clean not in seen:
            seen.add(tag_clean)
            tags.append(tag.strip())

    # Enforce YouTube's 500-character total limit
    total_chars = 0
    trimmed: list[str] = []
    for tag in tags:
        if total_chars + len(tag) + (1 if trimmed else 0) > _MAX_TAGS_LENGTH:
            break
        total_chars += len(tag) + (1 if trimmed else 0)
        trimmed.append(tag)

    return trimmed


def _build_title(topic: str, script: str | None) -> str:
    """Build an SEO-friendly title from topic or script heading."""
    if script:
        title = _extract_title_from_script(script)
        if title:
            return title[:_MAX_TITLE_LENGTH]

    # Clean up topic as title
    title = topic.strip()
    if len(title) > _MAX_TITLE_LENGTH:
        title = title[:_MAX_TITLE_LENGTH - 3] + "..."
    return title


def _extract_title_from_script(script: str) -> str:
    """Extract the H1 heading from a script, if present."""
    for line in script.split("\n"):
        line = line.strip()
        if line.startswith("# ") and not line.startswith("## "):
            return line[2:].strip()
    return ""


def _extract_summary(script: str, max_sentences: int = 3) -> str:
    """Extract the first few sentences from the script as a summary.

    Strips visual cue markers before extracting.
    """
    clean = _VISUAL_CUE_RE.sub("", script).strip()
    # Skip any leading heading
    lines = clean.split("\n")
    body_lines = []
    for line in lines:
        if line.strip().startswith("#"):
            continue
        if line.strip():
            body_lines.append(line.strip())

    text = " ".join(body_lines)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(sentences[:max_sentences])


def _extract_fenced_block(body: str) -> str:
    """Extract the first fenced code block from a markdown body."""
    in_block = False
    lines: list[str] = []
    for line in body.split("\n"):
        if line.strip().startswith("```") and not in_block:
            in_block = True
            continue
        elif line.strip().startswith("```") and in_block:
            break
        elif in_block:
            lines.append(line)
    return "\n".join(lines)
