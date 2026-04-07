---
tags: [pipeline, module, visuals]
module: visuals
status: spec
---

# Visuals Module

## Purpose

Generate or source visual assets (images, video clips) for each `[VISUAL: ...]` cue in the script.

## Interface

- **Input:** `PipelineContext` with `visual_cues` and `voiceover_timestamps`
- **Output:** Updated context with `visual_paths` (ordered list of image/video paths with timing)

## Visual Cue Format (from script)

```python
[
    {"index": 0, "description": "Animated Python logo on dark background", "timestamp_start": 0.0, "timestamp_end": 5.2},
    {"index": 1, "description": "Split screen showing messy code vs clean code", "timestamp_start": 5.2, "timestamp_end": 15.8},
    ...
]
```

## Providers

| Provider | Type | Cost | Quality | Notes |
|----------|------|------|---------|-------|
| `flux-fal` | AI generation via fal.ai | ~$0.01/image | High | Fast, good quality |
| `comfyui` | Local AI generation | Free (GPU needed) | High | Full control, slower |
| `placeholder` | Colored backgrounds with text | Free | Low | MVP fallback |
| `stock` | Stock photo API | Varies | Medium | Pexels/Unsplash API |

## Configuration

```yaml
visuals: flux-fal
visuals_config:
  style: "photorealistic, cinematic lighting"
  aspect_ratio: "16:9"
  resolution: "1280x720"
  negative_prompt: "text, watermark, blurry"
```

## Processing Steps

1. Parse `[VISUAL: ...]` cues from script
2. Calculate timing for each visual based on voiceover timestamps
3. Generate/source an image for each cue:
   - Enhance the description with style context from channel config
   - Generate image via selected provider
   - Save to output directory
4. Return ordered list of visual paths with timestamps

## Motion Effects

Static images are boring. The Editor module applies motion effects:
- **Ken Burns** — slow pan and zoom on static images
- **Fade transitions** — smooth transitions between visuals
- These are handled by the Editor, not the Visuals module

## MVP Implementation

Use simple colored backgrounds with the visual description as text overlay (via Pillow). This produces watchable (if ugly) output with zero cost. Upgrade to AI generation in Phase 3.
