"""Vault helpers — parse Obsidian notes (YAML frontmatter + markdown body).

Minimal surface for MVP: only the pieces needed to load a channel config.
The full helper set (write_note, find_notes, create_from_template, ...)
comes later — see 07-Development/Development Roadmap.md Step 1.2.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

_FRONTMATTER_RE = re.compile(
    r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z",
    re.DOTALL,
)

_YAML_BLOCK_RE = re.compile(
    r"```ya?ml\s*\n(.*?)\n```",
    re.DOTALL,
)


def read_note(path: Path) -> tuple[dict, str]:
    """Parse YAML frontmatter + markdown body from a note.

    Returns (frontmatter_dict, body_text). If the note has no frontmatter,
    returns ({}, full_text).
    """
    text = Path(path).read_text(encoding="utf-8")
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text

    frontmatter_text, body = match.groups()
    frontmatter = yaml.safe_load(frontmatter_text) or {}
    if not isinstance(frontmatter, dict):
        raise ValueError(f"Frontmatter in {path} is not a dict")
    return frontmatter, body


def extract_yaml_block(body: str, required_key: str | None = None) -> dict:
    """Find and parse a fenced ```yaml ... ``` block from markdown body.

    If required_key is given, returns the first block whose parsed dict
    contains that key at the top level. Otherwise returns the first block.
    Raises ValueError if no matching block is found.
    """
    for match in _YAML_BLOCK_RE.finditer(body):
        parsed = yaml.safe_load(match.group(1)) or {}
        if not isinstance(parsed, dict):
            continue
        if required_key is None or required_key in parsed:
            return parsed

    hint = f" containing '{required_key}'" if required_key else ""
    raise ValueError(f"No yaml code block{hint} found in body")
