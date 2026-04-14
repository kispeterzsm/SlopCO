"""Tests for src/core/vault.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.vault import (
    append_to_note,
    create_from_template,
    extract_yaml_block,
    find_notes,
    read_note,
    update_frontmatter,
    write_note,
)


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


class TestWriteNote:
    def test_roundtrip_with_frontmatter(self, tmp_path: Path):
        note = tmp_path / "sub" / "note.md"
        write_note(note, {"title": "Hello", "tags": ["a", "b"]}, "# Body\n\nText.\n")
        frontmatter, body = read_note(note)
        assert frontmatter == {"title": "Hello", "tags": ["a", "b"]}
        assert "# Body" in body
        assert "Text." in body

    def test_empty_frontmatter_writes_body_only(self, tmp_path: Path):
        note = tmp_path / "plain.md"
        write_note(note, {}, "just a plain note\n")
        assert note.read_text(encoding="utf-8") == "just a plain note\n"


class TestUpdateFrontmatter:
    def test_merges_and_preserves_body(self, tmp_path: Path):
        note = tmp_path / "task.md"
        write_note(note, {"status": "todo", "id": 1}, "body line 1\nbody line 2\n")
        update_frontmatter(note, {"status": "done", "updated": "2026-04-14"})
        frontmatter, body = read_note(note)
        assert frontmatter == {"status": "done", "id": 1, "updated": "2026-04-14"}
        assert "body line 1" in body
        assert "body line 2" in body


class TestAppendToNote:
    def test_appends_after_newline(self, tmp_path: Path):
        note = tmp_path / "log.md"
        write_note(note, {"tag": "log"}, "first entry\n")
        append_to_note(note, "second entry\n")
        text = note.read_text(encoding="utf-8")
        assert "first entry" in text
        assert text.endswith("second entry\n")
        frontmatter, _ = read_note(note)
        assert frontmatter == {"tag": "log"}

    def test_appends_to_nonexistent_file(self, tmp_path: Path):
        note = tmp_path / "new.md"
        append_to_note(note, "hello\n")
        assert note.read_text(encoding="utf-8") == "hello\n"


class TestFindNotes:
    def test_filters_by_scalar_field(self, tmp_path: Path):
        write_note(tmp_path / "a.md", {"status": "done", "id": 1}, "a\n")
        write_note(tmp_path / "b.md", {"status": "todo", "id": 2}, "b\n")
        write_note(tmp_path / "nested" / "c.md", {"status": "done", "id": 3}, "c\n")

        results = find_notes(tmp_path, status="done")
        ids = sorted(fm["id"] for _, fm, _ in results)
        assert ids == [1, 3]

    def test_filters_by_tag_membership(self, tmp_path: Path):
        write_note(tmp_path / "a.md", {"tags": ["research", "llm"]}, "a\n")
        write_note(tmp_path / "b.md", {"tags": ["ops"]}, "b\n")
        results = find_notes(tmp_path, tags="llm")
        assert len(results) == 1
        assert results[0][0].name == "a.md"


class TestCreateFromTemplate:
    def test_substitutes_variables(self, tmp_path: Path):
        template = tmp_path / "template.md"
        template.write_text(
            "---\ntitle: {{title}}\nid: {{id}}\n---\n\nHello {{name}}!\n",
            encoding="utf-8",
        )
        destination = tmp_path / "out" / "new.md"
        create_from_template(template, destination, {"title": "T", "id": "42", "name": "World"})
        frontmatter, body = read_note(destination)
        assert frontmatter == {"title": "T", "id": 42}
        assert "Hello World!" in body

    def test_leaves_templater_tokens_untouched(self, tmp_path: Path):
        template = tmp_path / "t.md"
        template.write_text(
            "created: <% tp.date.now('YYYY-MM-DD') %>\nname: {{name}}\n",
            encoding="utf-8",
        )
        destination = tmp_path / "new.md"
        create_from_template(template, destination, {"name": "bob"})
        text = destination.read_text(encoding="utf-8")
        assert "<% tp.date.now('YYYY-MM-DD') %>" in text
        assert "name: bob" in text
