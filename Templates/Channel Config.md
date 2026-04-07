---
tags: [channel, config]
channel_name: "<% tp.system.prompt('Channel name?') %>"
niche: "<% tp.system.prompt('Channel niche?') %>"
status: setup
created: "<% tp.date.now('YYYY-MM-DD') %>"
---

# Channel Config: <% tp.file.title %>

## Identity

- **Channel Name:** 
- **Niche:** 
- **Target Audience:** 
- **Content Style:** 
- **Tone:** 
- **Video Length Target:** 
- **Upload Schedule:** 

## Branding

- **Logo:** 
- **Color Palette:** 
- **Intro/Outro:** 
- **Watermark:** 

## Voice & Narration

- **TTS Provider:** edge-tts
- **Voice ID:** en-US-GuyNeural
- **Speed:** +10%

## Pipeline Configuration

```yaml
pipeline:
  scriptwriter: claude
  scriptwriter_config:
    model: claude-sonnet-4-6
    max_tokens: 4000
    style_notes: ""
  voiceover: edge-tts
  voiceover_config:
    voice: en-US-GuyNeural
    speed: "+10%"
  visuals: placeholder
  visuals_config:
    style: "minimalist"
    aspect_ratio: "16:9"
  editor: ffmpeg-default
  editor_config:
    resolution: "1920x1080"
    fps: 30
  thumbnail: pillow-only
  uploader: youtube-api
```

## Monetization

- **Ad Revenue:** enabled
- **Affiliate Programs:** See [[Affiliate Links]]

## Content Guidelines

- **Topics to Cover:** 
- **Topics to Avoid:** 
- **Script Template:** Hook → Body → CTA
- **Visual Style:** 

## YouTube Settings

- **Default Category:** 
- **Default Tags:** 
