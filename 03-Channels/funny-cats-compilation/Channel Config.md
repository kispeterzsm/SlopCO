---
tags: [channel, config]
channel_name: "Funny Cats Compilation"
channel_id: "funny-cats-compilation"
niche: "compilations / pets / funny animals"
status: setup
created: "2026-04-27"
---

# Channel Config: Funny Cats Compilation

Compilation videos showcasing the funniest cat clips from across the
internet. Pure clip-driven format — no AI narration, no scripted body.
Each video is 8–15 short clips strung together, original audio preserved,
optional music bed. Source attribution is automated and required.

## Identity

- **Channel Name:** Funny Cats Compilation
- **Niche:** Compilation videos — funny cats, cat fails, cat reactions
- **Target Audience:** Casual viewers looking for short bursts of feel-good
  animal content; the YouTube "Pets & Animals" category audience.
- **Content Style:** Clip compilations
- **Tone:** Light, playful, fast-paced
- **Video Length Target:** 3–6 minutes (10–15 clips)
- **Upload Schedule:** 2x per week (Tue/Fri) once content quality is validated

## Branding

- **Logo:** None (placeholder until first 10 videos validate the channel)
- **Color Palette:** #FFB347 (orange), #1A1A2E (dark), #F5F5F5 (light)
- **Intro/Outro:** None for MVP — straight into the clips
- **Watermark:** No

## Voice & Narration

- **TTS Provider:** N/A (no narration)
- **Voice ID:** N/A
- **Speed:** N/A
- **Custom Pronunciation:** N/A

## Pipeline Configuration

```yaml
pipeline:
  scriptwriter: none
  voiceover: none
  clips: multi-source
  clips_config:
    queries:
      - {platform: youtube, query: "funny cats short clip", max_candidates: 25, license_filter: "creativeCommon"}
      - {platform: youtube, query: "cat fail moment",       max_candidates: 25}
      - {platform: reddit,  subreddit: "AnimalsBeingDerps", sort: "top", time: "week", max_candidates: 25}
      - {platform: reddit,  subreddit: "CatsBeingCats",     sort: "top", time: "week", max_candidates: 25}
    target_clip_count: 12
    min_clips: 6
    min_duration_s: 5
    max_duration_s: 30
    target_total_duration_s: 240
    music_bed: "03-Channels/funny-cats-compilation/music/upbeat-bed.mp3"
    banned_terms: []
    creator_allow_bonus: []
    strict_filter: false
  visuals: none
  editor: compilation-ffmpeg
  editor_config:
    resolution: "1920x1080"
    fps: 30
    transition: "hard-cut"
    audio_normalize: true
    music_bed_volume: 0.25
    music_bed_ducking: true
  thumbnail: pillow-only
  thumbnail_config:
    text_color: "#FFFFFF"
    text_outline: "#000000"
    text_outline_width: 5
    brand_color: "#FFB347"
    background_style: gradient
  uploader: youtube-api
  uploader_config:
    youtube_refresh_token_env: YOUTUBE_REFRESH_TOKEN_FUNNY_CATS_COMPILATION
    privacy: unlisted
    category: "15"
    default_language: en
    default_tags: "funny cats, cat compilation, cat fails, funny animals, cat clips, pets"
    sources_section_header: "Clips featured in this video:"
    description_boilerplate: |
      Compilation of clips from across the internet. All clips are credited
      below — please support the original creators by visiting their channels.
      If you are a creator featured here and would like your clip removed,
      please contact us.
```

## Monetization

- **Ad Revenue:** disabled until first 10 uploads pass quality review
- **Affiliate Programs:** See [[Affiliate Links]]
- **Sponsorship:** Not yet

## Content Guidelines

- **Topics to Cover:** Cat antics, cat fails, cat reactions, kitten videos,
  cats vs. objects, cat-and-human moments
- **Topics to Avoid:** Animal abuse, distressing content, anything where
  the cat appears injured or seriously frightened, content from creators
  who have publicly opted out of compilations (see [[Compilation Content Policy]])
- **Visual Style:** Clip-driven; no overlays or graphics in MVP
- **Audio Style:** Original clip audio preserved, light upbeat music bed
  ducked under speech/clip audio

## YouTube Settings

- **Default Category:** Pets & Animals (15)
- **Default Tags:** funny cats, cat compilation, cat fails, funny animals, cat clips, pets
- **Description Template:** auto-generated from clip metadata — see
  `src/pipeline/uploader/metadata.py` (`build_sources_block`).

## Notes

First compilation channel for SlopCO. Starting unlisted to validate the
clip-discovery, attribution, and rendering pipeline before going public.
After 5 successful unlisted runs with clean attribution, switch privacy
to "public" in this config and continue. See
[[Compilation Content Policy]] for the takedown SOP.
