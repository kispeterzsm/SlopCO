---
tags: [pipeline, module, thumbnail]
module: thumbnail
status: spec
---

# Thumbnail Module

## Purpose

Generate a YouTube thumbnail that is eye-catching and clickable.

## Interface

- **Input:** `PipelineContext` with `topic`, `metadata`, `channel_config`
- **Output:** Updated context with `thumbnail_path`

## Thumbnail Requirements

- **Size:** 1280x720 pixels (YouTube standard)
- **Format:** PNG or JPEG
- **Readable at small sizes** — YouTube thumbnails are often viewed at 320x180
- **High contrast** — Stand out in search results and recommendations
- **Text overlay** — Short, punchy text (3-5 words max)

## Providers

| Provider | Description | Cost |
|----------|-------------|------|
| `flux-fal` | AI-generated background + text overlay via Pillow | ~$0.01 |
| `pillow-only` | Template-based with Pillow (text + shapes + colors) | Free |

## Composition

A good thumbnail typically has:
1. **Background** — Relevant image or gradient
2. **Main visual** — Product photo, face, or key graphic
3. **Text** — 3-5 words, large, high contrast
4. **Branding** — Channel logo or consistent style element

## Configuration

```yaml
thumbnail: flux-fal
thumbnail_config:
  style: "bold, high contrast"
  text_font: "Impact"
  text_color: "#FFFFFF"
  text_outline: "#000000"
  brand_color: "#FF0000"
```

## MVP Implementation

Use Pillow to create a solid color or gradient background with large text overlay. Simple but functional.
