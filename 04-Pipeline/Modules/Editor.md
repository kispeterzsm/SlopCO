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
| `ffmpeg-default` | Direct ffmpeg subprocess calls | Most control, most reliable. Narrated content (script + voiceover + stills). |
| `compilation-ffmpeg` | Compilation video assembly | Concatenates downloaded video clips with their original audio. See "Compilation provider" below. |
| `moviepy` | Python moviepy library | Easier API, uses ffmpeg under the hood. Not implemented yet. |

## Compilation provider

Used by clip-compilation channels (e.g., `funny-cats-compilation`).
Reads `request.clips: list[ClipAsset]` and `request.music_path` instead of
`visual_paths` + `voiceover_path`. Single ffmpeg invocation with
`filter_complex`:

1. **Per-clip normalization** — each clip is scaled with
   `force_original_aspect_ratio=decrease`, padded to the target
   resolution, set to constant fps and `yuv420p`. Audio is resampled to
   48 kHz stereo via `aresample=async=1:first_pts=0`. Clips without
   audio get a synthetic silent track from `anullsrc`.
2. **Concat** — `[v0][a0][v1][a1]...concat=n=N:v=1:a=1[vc][acraw]`. MVP
   uses hard cuts. xfade/acrossfade is on the v1.1 backlog and gated by
   `editor_config.transition: xfade`.
3. **Loudnorm** — `[acraw]loudnorm=I=-16:TP=-1.5:LRA=11[acnorm]` if
   `audio_normalize: true` (default). Single-pass for speed; switch to
   two-pass if quiet clips end up too loud.
4. **Music bed (optional)** — when `request.music_path` is set, the
   music track is loaded with `-stream_loop -1`, attenuated by
   `volume=<music_bed_volume>` (default 0.25), optionally
   sidechain-ducked against the speech track via
   `sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400`,
   then `amix=inputs=2:duration=first` against the speech track.
5. **Output** — H.264 + AAC mp4 at the configured CRF/preset.

Compilation-specific `editor_config` keys (in addition to the standard
keys):

```yaml
editor_config:
  resolution: "1920x1080"
  fps: 30
  transition: "hard-cut"        # MVP. "xfade" deferred to v1.1.
  audio_normalize: true
  music_bed_volume: 0.25
  music_bed_ducking: true
```

Subtitles are not produced by the compilation provider (no source
script). The standard `subtitle_*` keys are ignored.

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
