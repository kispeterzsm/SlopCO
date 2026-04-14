"""Tests for src/core/vault.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.vault import extract_yaml_block, read_note


class TestReadNote:
    def test_parses_frontmatter_and_body(self, tmp_path: Path):
        note = tmp_path / "note.md"
        note.write_text(
            "---\n"
            "title: Hello\n"
            "tags: [a, b]\n"
            "---\n"
            "\n"
            "# Body\n"
            "\n"
            "Some text.\n",
            encoding="utf-8",
        )
        frontmatter, body = read_note(note)
        assert frontmatter == {"title": "Hello", "tags": ["a", "b"]}
        assert "# Body" in body
        assert "Some text." in body

    def test_no_frontmatter(self, tmp_path: Path):
        note = tmp_path / "plain.md"
        note.write_text("just a plain note\n", encoding="utf-8")
        frontmatter, body = read_note(note)
        assert frontmatter == {}
        assert body == "just a plain note\n"

    def test_empty_frontmatter(self, tmp_path: Path):
        note = tmp_path / "empty_fm.md"
        note.write_text("---\n---\nbody here\n", encoding="utf-8")
        frontmatter, body = read_note(note)
        assert frontmatter == {}
        assert "body here" in body


class TestExtractYamlBlock:
    def test_finds_first_block(self):
        body = (
            "Intro text\n"
            "\n"
            "```yaml\n"
            "foo: 1\n"
            "bar: [a, b]\n"
            "```\n"
            "\n"
            "More text\n"
        )
        assert extract_yaml_block(body) == {"foo": 1, "bar": ["a", "b"]}

    def test_required_key_picks_matching_block(self):
        body = (
            "```yaml\n"
            "unrelated: true\n"
            "```\n"
            "\n"
            "```yaml\n"
            "pipeline:\n"
            "  voiceover: edge-tts\n"
            "```\n"
        )
        result = extract_yaml_block(body, required_key="pipeline")
        assert result == {"pipeline": {"voiceover": "edge-tts"}}

    def test_missing_block_raises(self):
        with pytest.raises(ValueError, match="No yaml code block"):
            extract_yaml_block("no code blocks here")

    def test_missing_required_key_raises(self):
        body = "```yaml\nfoo: 1\n```\n"
        with pytest.raises(ValueError, match="containing 'pipeline'"):
            extract_yaml_block(body, required_key="pipeline")
