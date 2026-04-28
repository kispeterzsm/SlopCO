---
tags: [pipeline, module, clips]
module: clips
status: spec
---

# Clips Module

## Purpose

Discover, curate, and download short video clips from public platforms
(YouTube, Reddit) for compilation-style channels. Sits between
`voiceover` and `visuals` in `PIPELINE_ORDER` and is skipped (`clips:
none`) for scripted-narration channels.

Strict separation of concerns:
- **Discovery** — provider-specific (YouTube Data API, PRAW). Returns
  `ClipCandidate` lists. No downloads.
- **Curation** — pure-Python heuristic scoring in `curation.py`. Filters
  by duration window and banned terms; ranks by duration-window-midpoint
  match plus a creator allow-list bonus.
- **Download** — shared yt-dlp wrapper in `downloader.py`. Caches by
  sha1(URL) so reruns are free.
- **Staging** — module-level. Symlinks/copies cached files into the
  per-video output directory so artifacts are colocated with the rest of
  the run.

## Interface

- **Input:** `PipelineContext` with `channel_config.pipeline.clips_config`
  populated.
- **Output:** Updated context with:
  - `context.clips: list[ClipAsset]` — typed list, used by the editor.
  - `context.metadata['clips']: list[dict]` — plain dicts, used by the
    uploader for attribution.
  - `context.music_path: Path | None` — set if `clips_config.music_bed`
    points to an existing file.

## Providers

| Provider             | Platform | Notes                                                         |
|----------------------|----------|---------------------------------------------------------------|
| `multi-source`       | both     | Dispatches per-query to YouTube/Reddit. The default.          |
| `youtube-search`     | YouTube  | Data API v3 search.list. Requires `YOUTUBE_DATA_API_KEY`.     |
| `reddit-subreddit`   | Reddit   | PRAW read-only. Requires `REDDIT_CLIENT_ID/SECRET/USER_AGENT`.|

## Configuration

```yaml
clips: multi-source
clips_config:
  queries:
    - {platform: youtube, query: "funny cats short clip", max_candidates: 25, license_filter: "creativeCommon"}
    - {platform: youtube, query: "cat fail moment",       max_candidates: 25}
    - {platform: reddit,  subreddit: "AnimalsBeingDerps", sort: "top", time: "week", max_candidates: 25}
    - {platform: reddit,  subreddit: "CatsBeingCats",     sort: "top", time: "week", max_candidates: 25}
  target_clip_count: 12         # how many clips end up in the final video
  min_clips: 6                  # raise InsufficientClipsError if fewer succeed
  min_duration_s: 5
  max_duration_s: 30
  target_total_duration_s: 240  # advisory; not enforced in MVP
  music_bed: "<vault-relative-path-or-absolute>"
  banned_terms: []
  creator_allow_bonus: []       # creators here get a +0.5 score bonus
  strict_filter: false          # if true, drop YouTube clips without creativeCommon license
```

## Processing Steps

1. Parse `clips_config` into a `ClipsConfig` dataclass (`from_raw`).
2. For each query, call `provider.discover(query)` and collect
   `ClipCandidate` lists.
3. Run `select_clips(candidates, config)` — drops out-of-window
   durations, banned-term titles, optionally non-CC YouTube clips. Dedup
   by URL. Score and sort.
4. Walk the ranked list, calling `download_clip(candidate, cache_dir)`.
   On `DownloadError` (geo-block, age-gate, removed, network failure),
   log and continue to the next candidate. Stop when `target_clip_count`
   succeed.
5. If the surviving count is below `min_clips`, raise
   `InsufficientClipsError`.
6. Stage each cached file into `output/{channel}/{video-id}/clips/` via
   symlink (with copy fallback). Populate `context.clips` and
   `context.metadata['clips']`.

## Caching

Downloaded clips are cached under
`output/.clip_cache/{platform}/{sha1_of_url}.mp4` (alongside a JSON
sidecar with the `ClipAsset` payload so reruns skip ffprobe). The cache
is shared across all channels — different channels searching for the
same clip do not pay the download twice.

The cache grows unbounded for now. A pruning utility is on the v1.1
backlog (LRU by atime, default 30 days).

## Failure Modes

| Failure                          | Behavior                                                |
|----------------------------------|---------------------------------------------------------|
| Provider creds missing           | `is_available()` returns False; the runner aborts.      |
| Single discover call fails       | Logged at WARNING; query skipped; loop continues.       |
| yt-dlp `DownloadError`           | Logged at WARNING; candidate skipped; fallback consumes the next ranked clip. |
| Post-download duration mismatch  | Clip dropped; fallback consumes the next ranked clip.   |
| Fewer than `min_clips` succeeded | `InsufficientClipsError` raised; the runner aborts.     |

## Output

```
output/{channel}/{video-id}/
├── clips/
│   ├── clip_000_<sha1>.mp4 → ../../.clip_cache/youtube/<sha1>.mp4
│   ├── clip_001_<sha1>.mp4
│   └── ...
└── ...

output/.clip_cache/
├── youtube/
│   ├── <sha1>.mp4
│   └── <sha1>.mp4.json
└── reddit/
    ├── <sha1>.mp4
    └── <sha1>.mp4.json
```

## Policy

See [[Compilation Content Policy]] for sourcing rules, attribution
requirements, the takedown SOP, and the strike-handling rules. The
`blocked-creators.txt` allow-list referenced by the curation step lives
at `01-Company/Policies/blocked-creators.txt`.
