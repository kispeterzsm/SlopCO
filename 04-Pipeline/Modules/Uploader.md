---
tags: [pipeline, module, uploader]
module: uploader
status: spec
---

# Uploader Module

## Purpose

Upload the final video to YouTube with optimized metadata and affiliate links.

## Interface

- **Input:** `PipelineContext` with `final_video_path`, `thumbnail_path`, `metadata`
- **Output:** Updated context with `metadata.youtube_url` and `metadata.youtube_id`

## Metadata

The uploader sets:
- **Title** — SEO-optimized, includes primary keyword
- **Description** — Video summary + affiliate links + channel boilerplate
- **Tags** — Relevant keywords (up to 500 characters)
- **Category** — From channel config
- **Thumbnail** — Upload custom thumbnail
- **Privacy** — Public, unlisted, or private
- **Schedule** — Publish at specific date/time (optional)

## Affiliate Link Injection

1. Load affiliate links from `03-Channels/{channel}/Affiliate Links.md`
2. Match relevant products to video topic
3. Insert into description using the channel's description template

## Provider

| Provider | Description |
|----------|-------------|
| `youtube-api` | Official YouTube Data API v3 via google-api-python-client |

## YouTube API Setup

1. Create a Google Cloud project
2. Enable YouTube Data API v3
3. Create OAuth 2.0 credentials
4. Run initial auth flow to get refresh token
5. Store credentials in `.env`

## Configuration

```yaml
uploader: youtube-api
uploader_config:
  privacy: public
  category: "28"  # Science & Technology
  default_language: en
  schedule_offset_hours: 0  # 0 = publish immediately
```

## Rate Limits

- YouTube API has a daily quota of 10,000 units
- Video upload costs 1,600 units
- ~6 uploads per day maximum
- Plan content calendar accordingly

## MVP Implementation

Skip uploader in MVP. Just produce the video file. Implement upload in Phase 3.
