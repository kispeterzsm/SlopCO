---
tags: [company, process, channels]
---

# Channel Launch Checklist

Use this checklist when setting up a new YouTube channel.

## Prerequisites

- [ ] YouTube account created for the channel
- [ ] YouTube API credentials generated and added to `.env`
- [ ] Channel niche and target audience defined
- [ ] At least one voice/TTS config tested and selected

## Setup Steps

### 1. Create Channel Directory
- [ ] Copy `03-Channels/_template/` to `03-Channels/{channel-name}/`
- [ ] Fill out `Channel Config.md` completely:
  - Channel name, niche, target audience
  - Voice/TTS settings
  - Visual style preferences
  - Pipeline module selections
  - Upload schedule

### 2. Branding
- [ ] Generate or design channel logo
- [ ] Define color palette and visual style
- [ ] Create channel banner
- [ ] Write channel description

### 3. Content Strategy
- [ ] Define 5-10 initial topic ideas in `Content Calendar.md`
- [ ] Set up script templates/style guide in Channel Config
- [ ] Research affiliate programs relevant to the niche
- [ ] Add affiliate links to `Affiliate Links.md`

### 4. Test Run
- [ ] Generate one test video through the pipeline
- [ ] Review output quality
- [ ] Adjust pipeline config if needed
- [ ] Upload test video (can be unlisted)

### 5. Go Live
- [ ] Schedule first batch of videos in Content Calendar
- [ ] Configure Channel Manager agent
- [ ] Notify Manager AI that channel is operational

## Post-Launch

- Channel Manager agent takes over daily operations
- Review analytics weekly for the first month
- Adjust strategy based on early performance data
