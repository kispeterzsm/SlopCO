---
tags: [agent-run, pipeline, vitality-digest]
date: 2026-04-28
channel: vitality-digest
video_id: "20260428-065538"
status: published
---

# Agent Run: Gut–Brain Axis Video — Vitality Digest

## Request

User asked for a new video on [[Channel Config|vitality-digest]]. Topic-research session produced 5 viral title candidates from April 2026 health-trend search; user picked option #4. They asked to:

1. Save the other 4 unused titles + sources back to the Content Calendar backlog.
2. Pass the research sources to **Gemini** when writing the script.
3. Include the sources in the **YouTube description**.

## Outcome

- **Title:** Your Gut Is Running Your Brain — And the Science Is Weirder Than You Think
- **Keywords:** gut-brain axis, microbiome, serotonin, mental health, nutrition, neuroscience, gut health
- **Sources file:** `03-Channels/vitality-digest/sources/2026-04-28-gut-brain.json` (5 references)
- **Output dir:** `output/vitality-digest/20260428-065538/`
- **Script:** 7,975 chars (≈1,050 spoken words; one-shot Gemini call, no retries needed)
- **Voiceover:** 406s (`voiceover.mp3`, edge-tts en-US-AvaMultilingualNeural)
- **Visuals:** 12 Pexels stills (`visuals/visual_000.png`–`visual_011.png`)
- **Final video:** `editor/final.mp4` (1920×1080, 30fps, ken-burns + subtitles)
- **Thumbnail:** `thumbnail/thumbnail.png` (1280×720)
- **YouTube URL:** https://youtu.be/_2x97-kv28U (unlisted per channel config)

## Code changes shipped this run

End-to-end "research sources" feature:
- `src/pipeline/base.py` — `PipelineContext.sources: list[dict] | None`.
- `src/pipeline/scriptwriter/providers.py` — `ScriptRequest.sources`, `build_user_prompt` now appends a "Reference material" section instructing the model to use sources as background context (no verbal citation).
- `src/pipeline/scriptwriter/module.py` — threads `context.sources` into `ScriptRequest`.
- `src/pipeline/uploader/metadata.py` — new `build_references_block`; `build_description` orders `summary → affiliate → references → clip-sources → boilerplate`.
- `src/pipeline/runner.py` — `build_context(..., sources=...)`.
- `src/cli.py` — `--sources <path/to/sources.json>` with strict schema validation.
- Tests across `test_scriptwriter`, `test_metadata`, `test_runner`, `test_cli`. Full suite: 300/300 passing.

## Issues

- **First upload attempt failed:** `RefreshError: invalid_grant: Token has been expired or revoked.` against `YOUTUBE_REFRESH_TOKEN_VITALITY_DIGEST`. User refreshed the token via `youtube auth`. Resume upload was driven through an inline Python invocation that re-built the `PipelineContext` (script, sources, final_video_path, thumbnail_path) and called `UploaderModule().execute(ctx)` directly — succeeded.
- **Custom thumbnail upload still 403:** "The authenticated user doesn't have permissions to upload and set custom video thumbnails." Same channel-verification blocker as the 2026-04-20 ozempic run. Video uploaded with default auto-thumbnail.

## Follow-ups

- **Add `--resume <video_id>` to `pipeline run`:** The inline Python recovery this run worked, but a first-class resume flag would make this trivial. It should reload script.txt + clips.json + final.mp4 + thumbnail.png from the `output/<channel>/<video_id>/` dir and run only the configured uploader (or a `--from <module>` sub-flag).
- **Channel phone verification:** Still pending at youtube.com/verify — required before custom thumbnails will attach for either of the two videos uploaded so far.
- **Source provenance in vault:** Content Calendar backlog now stores researched-but-not-yet-produced topics with their sources nested as bullet sub-lists. Future runs can pluck a topic + its sources straight from there.
