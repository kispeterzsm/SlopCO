---
tags: [pipeline, module, voiceover]
module: voiceover
status: spec
---

# Voiceover Module

## Purpose

Convert script text to speech audio with word-level timestamps for syncing visuals.

## Interface

- **Input:** `PipelineContext` with `script` (text extracted, no visual cues)
- **Output:** Updated context with `voiceover_path` (MP3) and `voiceover_timestamps`

## Timestamp Format

```python
[
    {"word": "Have", "start": 0.0, "end": 0.15},
    {"word": "you", "start": 0.15, "end": 0.25},
    {"word": "ever", "start": 0.25, "end": 0.45},
    ...
]
```

Timestamps enable:
- Subtitle generation (burned into video)
- Visual cue timing (sync image transitions to narration)

## Providers

| Provider | Quality | Cost | Timestamps | Notes |
|----------|---------|------|------------|-------|
| `edge-tts` | Good | Free | Via subtitle file | Microsoft Edge TTS, no API key needed |
| `elevenlabs` | Excellent | $5-99/mo | Via API | Best voices, cloning available |
| `coqui` | Good | Free (local) | Via model output | Requires GPU for real-time |

## Configuration

```yaml
voiceover: edge-tts
voiceover_config:
  voice: en-US-GuyNeural
  speed: "+10%"
  pitch: "+0Hz"
```

## Processing Steps

1. Strip `[VISUAL: ...]` markers from script to get narration text
2. Split into paragraphs/sections for manageable TTS chunks
3. Generate audio for each chunk
4. Concatenate audio files
5. Extract or generate word-level timestamps
6. Save `voiceover.mp3` and timestamps to output dir

## MVP Implementation

Use `edge-tts` Python package:
- Free, no API key
- Generates SRT subtitles alongside audio (parse for timestamps)
- Good voice selection
- Install: `pip install edge-tts`
