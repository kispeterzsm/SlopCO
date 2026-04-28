---
tags: [agent-run, pipeline, vitality-digest]
date: 2026-04-20
channel: vitality-digest
video_id: "20260420-132617"
status: published
---

# Agent Run: Ozempic Video — Vitality Digest

## Request

User asked for a new video on [[Channel Config|vitality-digest]] about Ozempic, with a viral-sounding title and informative content to maximise watch time.

## Outcome

- **Title:** Ozempic: What Really Happens Inside Your Body (The Science Everyone's Getting Wrong)
- **Keywords:** ozempic, semaglutide, weight loss, GLP-1, diabetes, appetite, health science
- **YouTube URL:** https://youtu.be/tyrHYs5LVhs (unlisted per channel config)
- **Output dir:** `output/vitality-digest/20260420-132617/`
- **Script:** 7,544 chars
- **Visuals:** 15 images (Pexels)
- **Final video:** `editor/final.mp4`

## Issues

- Gemini 2.5 Flash returned `503 UNAVAILABLE` on attempts 1–4 (model high demand). Succeeded on attempt 5 after retry loop with 90s backoff.
- Custom thumbnail upload failed with HTTP 403: *"The authenticated user doesn't have permissions to upload and set custom video thumbnails."* Channel needs phone verification at youtube.com/verify. Video uploaded successfully; default auto-thumbnail is in use.

## Follow-ups

- Verify channel phone number so future thumbnails (`thumbnail/thumbnail.png`) attach correctly.
- Consider adding retry/backoff inside `GeminiProvider` for `503 UNAVAILABLE` so the pipeline doesn't need an external retry loop.
