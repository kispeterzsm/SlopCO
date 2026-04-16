---
tags: [channel, config]
channel_name: "{{channel_name}}"
niche: "{{niche}}"
status: setup
created: "{{date}}"
---

# Channel Config: {{channel_name}}

## Identity

- **Channel Name:** {{channel_name}}
- **Niche:** {{niche}}
- **Target Audience:** {{describe target viewer}}
- **Content Style:** {{educational / review / listicle / tutorial / news}}
- **Tone:** {{professional / casual / entertaining / authoritative}}
- **Video Length Target:** {{5-10 min / 10-20 min / etc.}}
- **Upload Schedule:** {{e.g., 3x per week, Mon/Wed/Fri}}

## Branding

- **Logo:** {{path or description}}
- **Color Palette:** {{primary, secondary, accent colors}}
- **Intro/Outro:** {{description of intro/outro style}}
- **Watermark:** {{yes/no, description}}

## Voice & Narration

- **TTS Provider:** {{edge-tts / f5-tts}}
- **Voice ID:** {{e.g., en-US-GuyNeural}}
- **Speed:** {{e.g., +10%}}
- **Custom Pronunciation:** {{any words that need special handling}}

## Pipeline Configuration

```yaml
pipeline:
  scriptwriter: claude
  scriptwriter_config:
    model: claude-sonnet-4-6
    max_tokens: 4000
    style_notes: "{{channel-specific script style}}"
  voiceover: edge-tts
  voiceover_config:
    voice: en-US-GuyNeural
    speed: "+10%"
  visuals: pexels            # pexels (free stock photos) | flux-fal | placeholder
  visuals_config:
    style: "{{photorealistic / illustrated / minimalist}}"
    aspect_ratio: "16:9"
  editor: ffmpeg-default
  editor_config:
    resolution: "1920x1080"
    fps: 30
    subtitle_style: "{{font, size, position}}"
  thumbnail: flux-fal
  uploader: youtube-api
```

## Monetization

- **Ad Revenue:** {{enabled / disabled}}
- **Affiliate Programs:** See [[Affiliate Links]]
- **Sponsorship:** {{open to / not yet}}

## Content Guidelines

- **Topics to Cover:** {{describe the kinds of topics}}
- **Topics to Avoid:** {{anything off-brand or risky}}
- **Script Template:**
  - Hook (first 30 seconds): {{how to grab attention}}
  - Body: {{structure — listicle, narrative, tutorial}}
  - CTA: {{subscribe, like, check links in description}}
- **Visual Style:** {{describe the look — clean, tech, colorful, etc.}}

## YouTube Settings

- **Default Category:** {{e.g., Science & Technology}}
- **Default Tags:** {{comma-separated base tags}}
- **Description Template:**
  ```
  {{video-specific description}}

  ---
  {{affiliate links section}}
  ---
  {{channel boilerplate — subscribe CTA, social links}}
  ```

## Notes

{{Any additional notes about this channel}}
