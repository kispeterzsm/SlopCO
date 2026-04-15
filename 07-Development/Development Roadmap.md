---
tags: [development, roadmap]
---

# Development Roadmap

This roadmap is the authoritative plan for what to build and in what order. Developer agents should follow this when picking up development tasks.

---

## Phase 1: Core Framework + MVP Pipeline

**Goal:** `python -m src.cli pipeline run --topic "..." --channel channel-alpha` produces a watchable MP4.

**Priority:** Build from the bottom up — core utilities first, then pipeline modules, then CLI.

### Step 1.1: Project Setup
- [ ] Create `pyproject.toml` with all dependencies
- [ ] Create `src/__init__.py` and package structure
- [ ] Set up `tests/` directory

### Step 1.2: Core — Vault Helpers (`src/core/vault.py`)
**The foundation everything depends on.**
- [x] `read_note(path) -> (frontmatter, body)` — parse YAML frontmatter + markdown
- [x] `extract_yaml_block(body, required_key)` — parse fenced yaml blocks (MVP add)
- [x] `write_note(path, frontmatter, body)` — write with proper YAML + markdown formatting
- [x] `update_frontmatter(path, updates)` — partial frontmatter update without touching body
- [x] `append_to_note(path, content)` — append without disturbing existing content
- [x] `find_notes(folder, **filters)` — query notes by frontmatter fields
- [x] `create_from_template(template, destination, variables)` — variable substitution
- [x] Tests for implemented functions

### Step 1.3: Core — Config (`src/core/config.py`)
- [x] Load `.env` via python-dotenv
- [x] Load channel config from vault (Channel Config.md → ChannelConfig model)
- [x] Pydantic models for config validation
- [x] Tests

### Step 1.4: Pipeline — Base (`src/pipeline/base.py`)
- [x] `PipelineContext` dataclass
- [x] `PipelineModule` abstract base class
- [x] `PipelineRunner` — loads modules from registry, runs in sequence (lives in `src/pipeline/runner.py`)
- [x] Tests

### Step 1.5: Pipeline — Registry (`src/pipeline/registry.py`)
- [x] Module registry (maps provider names → classes) — lives in `src/pipeline/runner.py` for MVP
- [x] Explicit registration (`register_module` / `get_module`)
- [x] Resolve modules from channel config (PIPELINE_ORDER + `resolve_modules()`)
- [x] Tests

> **MVP note:** The pipeline centerpoint (runner + registry + vault/config) now lives in `src/pipeline/runner.py` + `src/core/vault.py` + `src/core/config.py`, driven by `scripts/test_voiceover.py` and `scripts/test_scriptwriter.py` against `03-Channels/test-channel/`. `src/cli.py` (Step 1.10) is still pending. `resolve_modules()` warns and skips steps that are configured in channel config but have no registered module — this is temporary MVP behavior to let partial runs work before visuals/editor land.

### Step 1.6: Pipeline — Scriptwriter (`src/pipeline/scriptwriter/`) ✅
- [x] Claude-based script generation (ClaudeProvider, lazy anthropic import)
- [x] Parse `[VISUAL: ...]` cues from generated script (`parse_visual_cues`)
- [x] Load channel style guide from config (`scriptwriter_config.style_notes`)
- [x] Provider abstraction (`ScriptwriterProvider` ABC) and registry
- [x] Registered in `runner._register_defaults()`
- [x] Tests with mocked LLM responses (24 passing)

### Step 1.7: Pipeline — Voiceover (`src/pipeline/voiceover/`) ✅
- [x] TTS provider abstraction (`TTSProvider`, `TTSResult`, `VoiceConfig`)
- [x] F5-TTS provider — SOTA quality, voice cloning, GPU required
- [x] edge-tts provider — free fallback for dev/testing
- [x] VoiceoverModule — strips visual cues, resolves provider, synthesizes
- [x] AAU AI-LAB SLURM integration for GPU cluster jobs
- [x] Provider registry (channel config selects provider)
- [x] Word-level timestamps (native for edge-tts, estimated for F5-TTS)
- [x] Tests (19 passing)

### Step 1.8: Pipeline — Visuals (`src/pipeline/visuals/`) ✅
- [x] MVP: Pillow-based text-on-colored-background (`PlaceholderProvider`)
- [x] Parse visual cues and generate one image per cue
- [x] Match channel color palette from config (`visuals_config.palette`)
- [x] `assign_cue_timings` enriches cues with `timestamp_start`/`timestamp_end` from voiceover
- [x] Provider abstraction (`VisualsProvider` ABC) and registry
- [x] Registered in `runner._register_defaults()`
- [x] Tests (23 passing)

### Step 1.9: Pipeline — Editor (`src/pipeline/editor.py`)
- [ ] ffmpeg-based video assembly
- [ ] Sequence visuals with timestamps
- [ ] Layer voiceover audio
- [ ] Burn subtitles
- [ ] Ken Burns effect on static images
- [ ] Output MP4 to `output/{channel}/{video-id}/`
- [ ] Tests

### Step 1.10: CLI (`src/cli.py`)
- [ ] `pipeline run --topic "..." --channel {name}` command
- [ ] Load channel config, create context, run pipeline
- [ ] Print progress to stdout
- [ ] Tests

---

## Phase 2: Agent Framework

**Goal:** Write instructions in `00-Dashboard/Inbox.md` → system executes them autonomously.

### Step 2.1: Core — LLM Provider (`src/core/llm_provider.py`)
- [ ] Abstraction over Anthropic API
- [ ] System prompt loading from vault
- [ ] Tool definitions for vault read/write, web search, code execution
- [ ] Configurable model selection

### Step 2.2: Core — Agent Base (`src/core/agent_base.py`)
- [ ] Base agent class with:
  - System prompt loading from department SOP
  - Scoped vault access
  - Task pickup and lifecycle management
  - Logging to `06-Logs/agent-runs/`
- [ ] Tests

### Step 2.3: Core — Message Bus (`src/core/message_bus.py`)
- [ ] File-based task polling
- [ ] Task assignment and status transitions
- [ ] Task dependency resolution
- [ ] Tests

### Step 2.4: Manager Agent (`src/agents/manager.py`)
- [ ] Watch `Inbox.md` for new instructions
- [ ] Decompose instructions into tasks
- [ ] Assign tasks to appropriate departments
- [ ] Track progress across all tasks
- [ ] Update `Activity Log.md`

### Step 2.5: Research Agent (`src/agents/researcher.py`)
- [ ] Pick up research tasks
- [ ] Web search capability
- [ ] Write structured findings to `02-Research/`
- [ ] Use Research Note template

### Step 2.6: Channel Manager Agent (`src/agents/channel_manager.py`)
- [ ] Topic selection based on niche and trends
- [ ] Script commissioning via pipeline
- [ ] Content calendar management
- [ ] Upload scheduling (delegates to pipeline)

### Step 2.7: CLI — Agent Commands
- [ ] `agent start manager` — run manager agent
- [ ] `agent start researcher` — run research agent
- [ ] `agent start channel-manager --channel {name}` — run channel manager
- [ ] `agent status` — show running agents

---

## Phase 3: Quality + Upload

**Goal:** Production-quality videos uploaded automatically.

### Step 3.1: AI Visual Generation
- [ ] fal.ai / Flux integration for image generation
- [ ] ComfyUI integration (optional, for local generation)
- [ ] Style-consistent generation across a video

### Step 3.2: Advanced Editor Features
- [ ] Background music mixing
- [ ] Smooth transitions between visuals
- [ ] Intro/outro templates
- [ ] Advanced subtitle styling (word-by-word highlight)

### Step 3.3: Thumbnail Generation
- [ ] AI-generated background image
- [ ] Text overlay with channel branding
- [ ] Multiple thumbnail options for A/B testing

### Step 3.4: YouTube Upload
- [ ] YouTube OAuth2 flow
- [ ] Video upload with metadata
- [ ] Affiliate link injection into descriptions
- [ ] Scheduled publishing
- [ ] Thumbnail upload

### Step 3.5: Developer Agent (`src/agents/developer.py`)
- [ ] Read research findings and development tasks
- [ ] Modify pipeline modules
- [ ] Run tests and validate changes
- [ ] Update documentation

---

## Phase 4: Self-Learning + Scale

**Goal:** System improves itself based on results.

### Step 4.1: Analytics Feedback Loop
- [ ] Pull YouTube analytics (views, CTR, retention)
- [ ] Log to `03-Channels/{channel}/Analytics/`
- [ ] Channel manager reads analytics to adjust topic selection

### Step 4.2: Multi-Channel Operations
- [ ] Multiple channel managers running in parallel
- [ ] Shared research across channels
- [ ] Cross-channel performance insights

### Step 4.3: A/B Testing
- [ ] Try different thumbnails per video
- [ ] Try different title formats
- [ ] Try different script styles
- [ ] Track and learn from results

### Step 4.4: Infrastructure (Optional)
- [ ] Redis message bus for faster agent coordination
- [ ] Web dashboard (FastAPI + HTMX) for monitoring
- [ ] Cron scheduling for daily agent runs
- [ ] Alerting for pipeline failures
