"""Tests for the metadata generation utilities."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.pipeline.uploader.metadata import (
    _extract_fenced_block,
    _extract_summary,
    _extract_title_from_script,
    build_description,
    build_tags,
    load_affiliate_links,
)


# --- Tests: _extract_title_from_script ---


class TestExtractTitleFromScript:
    def test_extracts_h1_heading(self):
        script = "# My Great Video\n\nSome body text here."
        assert _extract_title_from_script(script) == "My Great Video"

    def test_ignores_h2_headings(self):
        script = "## Not H1\n\nBody text."
        assert _extract_title_from_script(script) == ""

    def test_returns_empty_when_no_heading(self):
        script = "Just a plain script with no heading."
        assert _extract_title_from_script(script) == ""

    def test_strips_whitespace(self):
        script = "#   Padded Title  \n\nBody."
        assert _extract_title_from_script(script) == "Padded Title"


# --- Tests: _extract_summary ---


class TestExtractSummary:
    def test_extracts_first_sentences(self):
        script = "# Title\n\nFirst sentence. Second sentence. Third sentence. Fourth sentence."
        result = _extract_summary(script, max_sentences=2)
        assert result == "First sentence. Second sentence."

    def test_strips_visual_cues(self):
        script = "Hello world. [VISUAL: sunset image] More text here."
        result = _extract_summary(script, max_sentences=2)
        assert "[VISUAL" not in result
        assert "Hello world." in result

    def test_skips_headings(self):
        script = "# Title\n## Section\nActual content here."
        result = _extract_summary(script, max_sentences=1)
        assert "Title" not in result
        assert "Section" not in result
        assert "Actual content here." in result

    def test_empty_script(self):
        assert _extract_summary("") == ""


# --- Tests: _extract_fenced_block ---


class TestExtractFencedBlock:
    def test_extracts_first_block(self):
        body = "Some text\n\n```\nblock line 1\nblock line 2\n```\n\nMore text"
        assert _extract_fenced_block(body) == "block line 1\nblock line 2"

    def test_no_block_returns_empty(self):
        assert _extract_fenced_block("No code blocks here") == ""

    def test_ignores_language_hint(self):
        body = "```yaml\nkey: value\n```"
        assert _extract_fenced_block(body) == "key: value"


# --- Tests: build_description ---


class TestBuildDescription:
    def test_summary_only(self):
        result = build_description("A great video summary.")
        assert result == "A great video summary."

    def test_with_affiliate_block(self):
        result = build_description("Summary.", affiliate_block="Buy stuff here")
        assert "Summary." in result
        assert "---" in result
        assert "Buy stuff here" in result

    def test_with_boilerplate(self):
        result = build_description(
            "Summary.",
            boilerplate="Subscribe for more!",
        )
        assert "Subscribe for more!" in result

    def test_all_parts(self):
        result = build_description(
            "Summary.",
            affiliate_block="Links here",
            boilerplate="Channel info",
        )
        assert result.count("---") == 2
        assert "Summary." in result
        assert "Links here" in result
        assert "Channel info" in result

    def test_truncates_at_5000_chars(self):
        long_summary = "x" * 6000
        result = build_description(long_summary)
        assert len(result) <= 5000
        assert result.endswith("...")

    def test_empty_affiliate_block_excluded(self):
        result = build_description("Summary.", affiliate_block="  ")
        assert "---" not in result


# --- Tests: build_tags ---


class TestBuildTags:
    def test_merges_and_deduplicates(self):
        result = build_tags(["health", "fitness"], ["health", "wellness"])
        assert result == ["health", "fitness", "wellness"]

    def test_case_insensitive_dedup(self):
        result = build_tags(["Health"], ["health"])
        assert len(result) == 1

    def test_empty_inputs(self):
        assert build_tags([], []) == []
        assert build_tags([], None) == []

    def test_respects_500_char_limit(self):
        long_tags = [f"tag-{i:04d}" for i in range(200)]
        result = build_tags(long_tags, [])
        total = sum(len(t) for t in result) + max(0, len(result) - 1)
        assert total <= 500

    def test_strips_whitespace(self):
        result = build_tags(["  hello  ", " world "], [])
        assert result == ["hello", "world"]


# --- Tests: load_affiliate_links ---


class TestLoadAffiliateLinks:
    def test_returns_empty_when_file_missing(self, tmp_path):
        result = load_affiliate_links("nonexistent-channel", vault_root=tmp_path)
        assert result == ""

    def test_reads_description_template_block(self, tmp_path):
        channel_dir = tmp_path / "03-Channels" / "test-channel"
        channel_dir.mkdir(parents=True)
        affiliate_md = channel_dir / "Affiliate Links.md"
        affiliate_md.write_text(
            "---\ntags: [channel]\n---\n\n# Affiliate Links\n\n"
            "## Description Template Block\n\n"
            "```\n"
            "--- Gear & Links ---\n"
            "Check out my favorite products!\n"
            "```\n"
        )

        result = load_affiliate_links("test-channel", vault_root=tmp_path)
        assert "Gear & Links" in result
        assert "Check out my favorite products!" in result
