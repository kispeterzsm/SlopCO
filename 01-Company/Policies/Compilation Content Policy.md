---
tags: [policy, compilation, copyright]
status: active
created: "2026-04-27"
applies_to: [funny-cats-compilation]
---

# Compilation Content Policy

This policy governs SlopCO's compilation channels — channels that publish
videos assembled from short clips sourced from YouTube, Reddit, and similar
public platforms (e.g., `funny-cats-compilation`). It does not apply to
scripted-narration channels like `vitality-digest`.

## Posture

We assert a **transformative-compilation fair-use position**: each video
is a curated, themed selection of short clips, presented in a new
compilation context, with attribution to original creators. We do not
host raw, single-clip uploads, and we do not compete with creators for
the original viewership of their clips.

This is a defensible posture, **not** a guarantee. Content ID claims and
takedowns will happen anyway. The pipeline is designed around accepting
that.

## Sourcing Rules

1. **Allowed sources:** YouTube (Data API v3 search + yt-dlp download),
   Reddit (PRAW + yt-dlp on v.redd.it). Cross-posts hosted on
   YouTube/Streamable from a Reddit post are allowed.
2. **License preference:** Prefer `videoLicense=creativeCommon` on YouTube
   when results are sufficient. Channel config flag `strict_filter: true`
   enforces it. Default is permissive (Standard YouTube License accepted).
3. **Disallowed sources:** Direct TikTok scraping (deferred to v1.1
   pending a stable resolver). Direct Twitter/X scraping (same reason).
4. **Blocked creators:** A list of creator handles who have publicly
   opted out of compilation reuse, maintained at
   `01-Company/Policies/blocked-creators.txt`. The clip curator drops any
   candidate whose `creator` field matches an entry (case-insensitive).
   Creators are added to this list on takedown receipt or upon written
   request.

## Attribution Requirements

Every uploaded compilation video MUST include a "Clips featured in this
video:" section in the description, listing each clip's title, creator,
and source URL. This is generated automatically by
`src/pipeline/uploader/metadata.py` (`build_sources_block`) and is not
optional. A video that fails to generate the sources block must NOT be
uploaded — the channel manager agent should fail the run instead.

## Content ID and Strikes

- **Content ID claims** (automated copyright matches): expected and
  acceptable. They route ad revenue to the original creator and may
  geo-block the video. Do not dispute the first claim on any clip; just
  accept and move on. Track claim counts per channel — if a single
  channel exceeds 50% claim rate across 10 consecutive uploads, pause
  uploads and review the curation heuristics.
- **Copyright strikes** (formal DMCA takedowns): a strike is a serious
  event. YouTube's three-strikes policy terminates the channel. On
  receipt of any strike:
  1. Immediately set the offending video to private.
  2. Add the affected creator to `blocked-creators.txt`.
  3. Do not file a counter-notification unless attribution is correct
     and the use is unambiguously fair use — counter-notifications
     trigger litigation risk.
  4. After two strikes from any single channel, pause all uploads
     pending a manual review by the user.

## Takedown SOP

If a creator emails or otherwise requests removal of their clip:

1. Set the affected video to private within 24 hours of receipt.
2. Add the creator (handle and any known aliases) to
   `blocked-creators.txt`.
3. Reply confirming removal.
4. Re-render the video without that creator's clip if other clips
   remain — only re-publish if the curated set still meets
   `min_clips`. Otherwise, leave private and replace in the calendar.

## Privacy Defaults

New compilation channels default to `privacy: unlisted` for the first
five videos. Switch to `public` only after a manual quality review of
those five (audio levels, attribution accuracy, clip selection). The
channel config in `03-Channels/{channel}/Channel Config.md` is the
source of truth for the privacy flag.

## Music Beds

Only royalty-free music with a license that permits monetized YouTube
use. Pixabay Music and the YouTube Audio Library are the recommended
sources. Adding copyrighted music compounds Content ID risk and is
forbidden.

## Review Cadence

This policy is reviewed quarterly, or immediately on:
- Receipt of any copyright strike.
- A material change in YouTube's compilation policy.
- Onboarding a new compilation channel.
