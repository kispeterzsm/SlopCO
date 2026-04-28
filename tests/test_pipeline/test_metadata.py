"""Tests for the metadata generation utilities."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.pipeline.uploader.metadata import (
    _extract_fenced_block,
    _extract_summary,
    _extract_title_from_script,
    build_description,
    build_references_block,
    build_sources_block,
    build_tags,
    generate_metadata,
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

    def test_with_sources_block_orders_before_boilerplate(self):
        result = build_description(
            "Summary.",
            sources_block="Sources:\n- A — url",
            boilerplate="Channel info",
        )
        # sources must appear ahead of boilerplate so truncation drops boilerplate first
        assert result.index("Sources") < result.index("Channel info")

    def test_with_all_four_parts(self):
        result = build_description(
            "Summary.",
            affiliate_block="Links here",
            sources_block="Sources block",
            boilerplate="Channel info",
        )
        assert result.count("---") == 3
        # Order: summary, affiliate, sources, boilerplate
        assert result.index("Summary.") < result.index("Links here")
        assert result.index("Links here") < result.index("Sources block")
        assert result.index("Sources block") < result.index("Channel info")

    def test_with_references_block_orders_between_affiliate_and_sources(self):
        result = build_description(
            "Summary.",
            affiliate_block="AFF",
            sources_block="CLIPSRC",
            boilerplate="BOILER",
            references_block="REFS",
        )
        # Order: summary → affiliate → references → clip-sources → boilerplate
        assert result.index("Summary.") < result.index("AFF")
        assert result.index("AFF") < result.index("REFS")
        assert result.index("REFS") < result.index("CLIPSRC")
        assert result.index("CLIPSRC") < result.index("BOILER")

    def test_references_only_no_clip_sources(self):
        result = build_description(
            "Summary.",
            references_block="Sources:\n- [A](u)",
        )
        assert "Summary." in result
        assert "Sources:" in result
        assert "[A](u)" in result

    def test_empty_references_block_excluded(self):
        result = build_description("Summary.", references_block="  ")
        assert "---" not in result

    def test_truncates_at_5000_chars(self):
        long_summary = "x" * 6000
        result = build_description(long_summary)
        assert len(result) <= 5000
        assert result.endswith("...")

    def test_empty_affiliate_block_excluded(self):
        result = build_description("Summary.", affiliate_block="  ")
        assert "---" not in result

    def test_empty_sources_block_excluded(self):
        result = build_description("Summary.", sources_block="  ")
        assert "---" not in result


# --- Tests: build_sources_block ---


class TestBuildSourcesBlock:
    def test_empty_clips_returns_empty(self):
        assert build_sources_block([], "Sources:") == ""

    def test_basic_format(self):
        clips = [
            {
                "source_title": "Cat Does Thing",
                "creator": "@whiskersmcgee",
                "source_url": "https://youtu.be/abc",
                "platform": "youtube",
            }
        ]
        result = build_sources_block(clips, "Clips featured in this video:")
        assert result.startswith("Clips featured in this video:")
        assert '- "Cat Does Thing" by @whiskersmcgee — https://youtu.be/abc' in result

    def test_reddit_includes_subreddit(self):
        clips = [
            {
                "source_title": "Sleepy kitten",
                "creator": "u/SnoringCat",
                "source_url": "https://reddit.com/r/CatsBeingCats/comments/x",
                "platform": "reddit",
                "subreddit": "CatsBeingCats",
            }
        ]
        result = build_sources_block(clips, "Sources:")
        assert "(r/CatsBeingCats)" in result

    def test_missing_fields_use_fallbacks(self):
        clips = [{"source_url": "https://x"}]
        result = build_sources_block(clips, "Sources:")
        assert "Untitled" in result
        assert "Unknown" in result

    def test_multiple_clips(self):
        clips = [
            {"source_title": "A", "creator": "a", "source_url": "u1", "platform": "youtube"},
            {"source_title": "B", "creator": "b", "source_url": "u2", "platform": "youtube"},
        ]
        result = build_sources_block(clips, "Sources:")
        assert result.count("- ") == 2


# --- Tests: build_references_block ---


class TestBuildReferencesBlock:
    def test_empty_sources_returns_empty(self):
        assert build_references_block([], "Sources:") == ""

    def test_renders_markdown_links(self):
        sources = [
            {"title": "Mind Remake", "url": "https://example.com/a"},
            {"title": "Live Science", "url": "https://example.com/b"},
        ]
        result = build_references_block(sources, "Sources:")
        assert result.startswith("Sources:")
        assert "- [Mind Remake](https://example.com/a)" in result
        assert "- [Live Science](https://example.com/b)" in result

    def test_missing_url_renders_title_alone(self):
        result = build_references_block([{"title": "Headline only"}], "Sources:")
        assert "- Headline only" in result
        assert "(" not in result.split("Sources:")[1]

    def test_missing_title_falls_back_to_untitled(self):
        result = build_references_block([{"url": "https://x"}], "Sources:")
        assert "Untitled" in result

    def test_strips_whitespace(self):
        sources = [{"title": "  spaced  ", "url": "  https://x  "}]
        result = build_references_block(sources, "Sources:")
        assert "- [spaced](https://x)" in result


# --- Tests: generate_metadata sources integration ---


class TestGenerateMetadataWithSources:
    def _make_context(self, tmp_path, sources, script="# Title\n\nSummary sentence."):
        from src.core.config import ChannelConfig
        from src.pipeline.base import PipelineContext

        channel_config = ChannelConfig(
            channel_id="test-channel",
            channel_name="Test Channel",
            pipeline={
                "scriptwriter": "claude",
                "scriptwriter_config": {},
                "voiceover": "edge-tts",
                "voiceover_config": {},
                "uploader": "youtube-api",
                "uploader_config": {
                    "default_tags": "test",
                    "category": "26",
                    "privacy": "unlisted",
                    "description_boilerplate": "Subscribe!",
                },
            },
        )
        return PipelineContext(
            channel_id="test-channel",
            video_id="vid-001",
            topic="A topic",
            keywords=["k1"],
            output_dir=tmp_path,
            channel_config=channel_config,
            sources=sources,
            script=script,
        )

    def test_sources_appear_in_description(self, tmp_path):
        ctx = self._make_context(
            tmp_path,
            sources=[
                {"title": "Paper A", "url": "https://example.com/a"},
                {"title": "Paper B", "url": "https://example.com/b"},
            ],
        )
        meta = generate_metadata(ctx)
        assert "Sources:" in meta["description"]
        assert "[Paper A](https://example.com/a)" in meta["description"]
        assert "[Paper B](https://example.com/b)" in meta["description"]
        # References go before boilerplate, after summary.
        assert meta["description"].index("Sources:") < meta["description"].index(
            "Subscribe!"
        )

    def test_no_sources_no_section(self, tmp_path):
        ctx = self._make_context(tmp_path, sources=None)
        meta = generate_metadata(ctx)
        assert "Sources:" not in meta["description"]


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
