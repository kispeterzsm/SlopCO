---
tags: [channel, config]
channel_name: "SlopCO Test Channel"
channel_id: "test-channel"
niche: "internal testing"
status: active
created: "2026-04-14"
---

# Channel Config: SlopCO Test Channel

Internal channel used for smoke-testing the pipeline end-to-end. Not a real
YouTube channel — output lands in `output/test-channel/` and is never
uploaded. CPU-only configuration so it can run on any dev machine.

## Identity

- **Channel Name:** SlopCO Test Channel
- **Niche:** Internal pipeline testing
- **Target Audience:** SlopCO developers and agents
- **Content Style:** Smoke test
- **Tone:** Neutral, clear, no music
- **Video Length Target:** 10–60 seconds
- **Upload Schedule:** Never — this channel does not publish

## Branding

- **Logo:** None
- **Color Palette:** Plain (black background, white text)
- **Intro/Outro:** None
- **Watermark:** No

## Voice & Narration

- **TTS Provider:** edge-tts
- **Voice ID:** en-US-AndrewMultilingualNeural
- **Speed:** +0%
- **Custom Pronunciation:** None

## Pipeline Configuration

```yaml
pipeline:
  scriptwriter: claude
  scriptwriter_config:
    model: claude-sonnet-4-6
    max_tokens: 1000
    style_notes: "Short, clear sentences. Smoke-test content only."
  voiceover: edge-tts
  voiceover_config:
    voice: en-US-AndrewMultilingualNeural
    speed: "+0%"
  visuals: placeholder
  visuals_config:
    style: "solid color background"
    aspect_ratio: "16:9"
    resolution: "1280x720"
    palette: ["#000000"]
  editor: ffmpeg-default
  editor_config:
    resolution: "1280x720"
    fps: 30
    subtitle_style: "plain white, bottom-center"
  thumbnail: placeholder
  uploader: none
```

## Monetization

- **Ad Revenue:** disabled
- **Affiliate Programs:** None
- **Sponsorship:** Never

## Content Guidelines

- **Topics to Cover:** Whatever the test harness throws at it
- **Topics to Avoid:** Real topics (this channel does not publish)
- **Script Template:**
  - Hook: "This is a test of the SlopCO pipeline."
  - Body: Whatever the caller supplies
  - CTA: None
- **Visual Style:** Solid color with burned-in text, no generation

## YouTube Settings

- **Default Category:** N/A
- **Default Tags:** test, smoke
- **Description Template:** N/A

## Notes

This channel is managed by [[PipelineRunner]] and is the default target for
`scripts/test_voiceover.py` and future pipeline smoke tests.
