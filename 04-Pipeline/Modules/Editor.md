---
tags: [pipeline, module, editor]
module: editor
status: spec
---

# Editor Module

## Purpose

Assemble voiceover, visuals, music, and subtitles into a final video file.

## Interface

- **Input:** `PipelineContext` with `voiceover_path`, `visual_paths`, `music_path` (optional), `voiceover_timestamps`
- **Output:** Updated context with `final_video_path`

## Assembly Steps

1. **Create visual track:** Sequence images/clips according to timestamps, apply Ken Burns effects
2. **Add voiceover:** Layer narration audio as primary track
3. **Add music:** Layer background music at reduced volume (20-30% of narration)
4. **Burn subtitles:** Use timestamps to render word-by-word or phrase-by-phrase subtitles
5. **Add intro/outro:** If channel config specifies intro/outro, prepend/append them
6. **Render:** Export as MP4 (H.264 video, AAC audio)

## Providers

| Provider | Description | Notes |
|----------|-------------|-------|
| `ffmpeg-default` | Direct ffmpeg subprocess calls | Most control, most reliable |
| `moviepy` | Python moviepy library | Easier API, uses ffmpeg under the hood |

## Configuration

```yaml
editor: ffmpeg-default
editor_config:
  resolution: "1920x1080"
  fps: 30
  video_codec: libx264
  audio_codec: aac
  subtitle_font: "Arial"
  subtitle_size: 48
  subtitle_position: bottom
  ken_burns_speed: 0.03
  transition_duration: 0.5
  music_volume: 0.25
```

## Subtitle Styling

Subtitles should be styled for readability:
- White text with black outline/shadow
- Large enough to read on mobile (48px+ at 1080p)
- Positioned in lower third
- 2-4 words at a time, synced to narration

## Output

```
output/{channel}/{video-id}/
├── script.md
├── voiceover.mp3
├── visuals/
│   ├── 001.png
│   ├── 002.png
│   └── ...
├── music.mp3
└── final.mp4
```

## MVP Implementation

Use ffmpeg via subprocess. Build the ffmpeg filter complex programmatically:
- `concat` filter for sequencing visuals
- `overlay` for subtitles
- `amix` for audio mixing
- `zoompan` for Ken Burns effect

This requires ffmpeg installed (it is on this system).
