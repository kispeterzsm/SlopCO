---
tags: [channel, config]
channel_name: "Vitality Digest"
channel_id: "vitality-digest"
niche: "health & wellness"
status: active
created: "2026-04-17"
---

# Channel Config: Vitality Digest

Short-form health and wellness content — science-backed tips on nutrition,
fitness, sleep, and mental health. The goal is trustworthy, actionable advice
delivered in a calm, authoritative tone. No hype, no miracle cures.

## Identity

- **Channel Name:** Vitality Digest
- **Niche:** Health & wellness (nutrition, fitness, sleep, longevity, mental health)
- **Target Audience:** Adults 25-50 interested in improving their health with evidence-based advice
- **Content Style:** Educational listicles and explainers
- **Tone:** Calm, trustworthy, authoritative — like a knowledgeable friend
- **Video Length Target:** 6-10 minutes
- **Upload Schedule:** 3x per week (Mon/Wed/Fri)

## Branding

- **Logo:** None (text-only for now)
- **Color Palette:** #2ECC71 (green primary), #1A1A2E (dark background), #F5F5F5 (light text)
- **Intro/Outro:** None for MVP — jump straight into content
- **Watermark:** No

## Voice & Narration

- **TTS Provider:** edge-tts
- **Voice ID:** en-US-AvaMultilingualNeural
- **Speed:** +5%
- **Custom Pronunciation:** None

## Pipeline Configuration

```yaml
pipeline:
  scriptwriter: gemini
  scriptwriter_config:
    model: gemini-2.5-flash
    max_tokens: 4000
    style_notes: >
      Write like a calm, knowledgeable health educator. Use evidence-based
      claims. Include specific numbers and studies when possible. Avoid
      medical advice disclaimers in the script body (we add them in the
      description). Structure as a listicle or narrative explainer. Include
      a compelling hook in the first 15 seconds. End with a clear takeaway
      and a gentle CTA to subscribe.
    target_duration_seconds: 480
  voiceover: edge-tts
  voiceover_config:
    voice: en-US-AvaMultilingualNeural
    speed: "+5%"
  visuals: pexels
  visuals_config:
    style: "health, wellness, nature, fitness"
    aspect_ratio: "16:9"
    resolution: "1920x1080"
    palette: ["#2ECC71", "#1A1A2E", "#27AE60", "#2C3E50", "#16A085"]
  editor: ffmpeg-default
  editor_config:
    resolution: "1920x1080"
    fps: 30
    subtitle_style: "white, bottom-center, Fontsize=26"
    ken_burns: true
  thumbnail: pillow-only
  thumbnail_config:
    text_color: "#FFFFFF"
    text_outline: "#000000"
    text_outline_width: 5
    brand_color: "#2ECC71"
    background_style: gradient
  uploader: youtube-api
  uploader_config:
    youtube_refresh_token_env: YOUTUBE_REFRESH_TOKEN_VITALITY_DIGEST
    privacy: unlisted
    category: "26"
    default_language: en
    default_tags: "health, wellness, nutrition, fitness, longevity, mental health, science"
    description_boilerplate: >
      Subscribe for science-backed health tips on a regular basis!

      Disclaimer: This content is for informational purposes only and is not
      medical advice. Always consult a healthcare professional before making
      changes to your diet or exercise routine.
```

## Monetization

- **Ad Revenue:** enabled (once eligible)
- **Affiliate Programs:** See [[Affiliate Links]]
- **Sponsorship:** Not yet — build audience first

## Content Guidelines

- **Topics to Cover:** Nutrition science, exercise benefits, sleep optimization, stress management, longevity research, common health myths, seasonal wellness tips
- **Topics to Avoid:** Miracle cures, extreme diets, unproven supplements, medical diagnoses, political health topics
- **Script Template:**
  - Hook (first 15 seconds): Surprising fact or question
  - Body: 5-7 key points with evidence
  - CTA: "If you found this helpful, subscribe for more science-backed health tips."
- **Visual Style:** Clean, natural imagery — fruits, vegetables, people exercising, nature scenes, calm environments

## YouTube Settings

- **Default Category:** Howto & Style (26)
- **Default Tags:** health, wellness, nutrition, fitness, longevity, mental health, science
- **Description Template:**
  ```
  {{video-specific description}}

  ---
  {{affiliate links section}}
  ---
  Subscribe for science-backed health tips every Mon/Wed/Fri.

  Disclaimer: This content is for informational purposes only and is not
  medical advice. Always consult a healthcare professional before making
  changes to your diet or exercise routine.
  ```

## Notes

First channel for SlopCO. Starting with unlisted uploads to validate quality
before switching to public. Focus on building a library of 10+ videos before
promoting.
