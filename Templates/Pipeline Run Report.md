---
tags: [log, pipeline-run]
channel: "{{channel}}"
video_id: "{{video_id}}"
topic: "{{topic}}"
status: "{{success/failed}}"
started: "{{timestamp}}"
completed: "{{timestamp}}"
duration_seconds: 0
---

# Pipeline Run: {{video_id}}

## Configuration

- **Channel:** {{channel}}
- **Topic:** {{topic}}
- **Pipeline modules:** scriptwriter → voiceover → visuals → editor

## Module Results

| Module | Status | Duration | Notes |
|--------|--------|----------|-------|
| Scriptwriter | | | |
| Voiceover | | | |
| Visuals | | | |
| Editor | | | |
| Thumbnail | | | |
| Uploader | | | |

## Output

- **Script:** `output/{{channel}}/{{video_id}}/script.md`
- **Voiceover:** `output/{{channel}}/{{video_id}}/voiceover.mp3`
- **Final Video:** `output/{{channel}}/{{video_id}}/final.mp4`
- **Thumbnail:** `output/{{channel}}/{{video_id}}/thumbnail.png`
- **YouTube URL:** 

## Errors

_None / describe any issues encountered_

## Notes

_Any observations about quality, performance, or things to improve_
