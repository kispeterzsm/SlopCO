"""Vault helpers — read and write Obsidian notes (YAML frontmatter + markdown body)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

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


def write_note(path: Path, frontmatter: dict, body: str) -> None:
    """Write a note with YAML frontmatter + markdown body.

    Empty frontmatter writes the body only, no fence block.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if frontmatter:
        fm_text = yaml.safe_dump(frontmatter, sort_keys=False).rstrip()
        text = f"---\n{fm_text}\n---\n\n{body}"
    else:
        text = body

    path.write_text(text, encoding="utf-8")


def update_frontmatter(path: Path, updates: dict) -> None:
    """Merge updates into a note's frontmatter (shallow), preserving body."""
    frontmatter, body = read_note(path)
    merged = {**frontmatter, **updates}
    write_note(path, merged, body)


def append_to_note(path: Path, content: str) -> None:
    """Append content to a note. Does not re-serialize frontmatter."""
    path = Path(path)
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    if existing and not existing.endswith("\n"):
        existing += "\n"
    path.write_text(existing + content, encoding="utf-8")


def find_notes(
    folder: Path,
    **filters: Any,
) -> list[tuple[Path, dict, str]]:
    """Query notes under folder by frontmatter fields.

    Returns a list of (path, frontmatter, body) tuples for notes whose
    frontmatter matches all filter kwargs. Scalar filters use equality;
    if a frontmatter value is a list, the filter matches when the value
    is in that list (useful for `tags`).
    """
    results: list[tuple[Path, dict, str]] = []
    for note_path in sorted(Path(folder).rglob("*.md")):
        try:
            frontmatter, body = read_note(note_path)
        except ValueError:
            continue

        if all(_frontmatter_matches(frontmatter, key, value) for key, value in filters.items()):
            results.append((note_path, frontmatter, body))
    return results


def _frontmatter_matches(frontmatter: dict, key: str, expected: Any) -> bool:
    if key not in frontmatter:
        return False
    actual = frontmatter[key]
    if isinstance(actual, list):
        return expected in actual
    return actual == expected


def create_from_template(
    template_path: Path,
    destination: Path,
    variables: dict[str, Any],
) -> None:
    """Scaffold a new note from a template, substituting {{var}} placeholders.

    Templater `<% tp.* %>` tokens are left untouched — those are for
    Obsidian's interactive use, not Python agents.
    """
    template_text = Path(template_path).read_text(encoding="utf-8")
    rendered = template_text
    for key, value in variables.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", str(value))

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(rendered, encoding="utf-8")
