---
tags: [company, process, pipeline]
---

# Video Production Workflow

## Overview

The video production pipeline transforms a topic into a published YouTube video through a chain of modular steps. Each step is a swappable module with defined inputs and outputs.

## Pipeline Flow

```
1. Topic Selection
   └── Channel Manager picks topic based on niche, trends, analytics
   └── Output: topic, angle, target keywords

2. Script Writing
   └── LLM generates script with visual cues
   └── Input: topic, channel style guide, research docs
   └── Output: script.md with [VISUAL: ...] markers

3. Voiceover Generation
   └── TTS service converts script to speech
   └── Input: script text, voice config
   └── Output: voiceover.mp3, word-level timestamps

4. Visual Generation
   └── AI generates or sources images/clips for each [VISUAL] cue
   └── Input: visual descriptions from script, style config
   └── Output: ordered visual assets with timestamps

5. Music Selection
   └── Pick background music matching mood and length
   └── Input: video duration, mood
   └── Output: music.mp3

6. Video Assembly
   └── ffmpeg combines all assets with transitions, Ken Burns, subtitles
   └── Input: voiceover, visuals, music, timestamps
   └── Output: final.mp4

7. Thumbnail Generation
   └── AI generates thumbnail with text overlay
   └── Input: topic, key visual, channel branding
   └── Output: thumbnail.png

8. Upload
   └── YouTube API uploads with metadata and affiliate links
   └── Input: final.mp4, thumbnail, title, description, tags
   └── Output: YouTube video URL
```

## Quality Gates

- After step 2: Script must meet minimum word count and include visual cues
- After step 3: Audio must be clear, correct pronunciation, appropriate pacing
- After step 6: Video must be correct duration, no blank frames, audio synced
- After step 7: Thumbnail must be readable at small sizes

## Error Handling

- If any step fails, log the error and stop the pipeline
- Don't upload broken videos — a failed pipeline is better than a bad video
- Retry transient errors (API timeouts) up to 3 times
- Log all failures to `06-Logs/pipeline-runs/`

## See Also

- [[Pipeline Overview]] — Technical architecture
- `04-Pipeline/Modules/` — Per-module specifications
- [[Development Roadmap]] — Build order
