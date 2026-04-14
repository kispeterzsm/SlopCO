---
tags: [development, tech-stack]
---

# Tech Stack

## Decisions and Rationale

| Component | Technology | Why |
|-----------|-----------|-----|
| **Language** | Python 3.12+ | Best ecosystem for media processing, AI libraries, and scripting |
| **Agent Runtime** | Anthropic API (Claude) | Primary LLM for all agents; Claude Code also available as subprocess |
| **LLM Abstraction** | `litellm` or thin custom wrapper | Swap between Claude, GPT, local models without changing agent code |
| **TTS (MVP/Dev)** | `edge-tts` | Free, no API key, decent quality, no GPU needed |
| **TTS (Production)** | F5-TTS | SOTA open-source, MIT license, flow-matching, voice cloning, runs on AAU AI-LAB GPU cluster |
| **Image Generation** | Flux via fal.ai or local ComfyUI | Cost-effective, high quality |
| **Video Assembly** | ffmpeg (subprocess) | Industry standard, already installed |
| **YouTube Upload** | `google-api-python-client` | Official Google API client |
| **Vault I/O** | `pyyaml` + custom markdown parser | Parse YAML frontmatter + markdown body |
| **Config** | `pydantic` + `python-dotenv` | Type-safe config from .env and vault |
| **Testing** | `pytest` | Standard Python testing |
| **Package Management** | `uv` or `pip` with `pyproject.toml` | Modern Python packaging |

## Dependencies (pyproject.toml)

### Core
- `anthropic` — Claude API client
- `pydantic` — Config validation and data models
- `python-dotenv` — Load .env files
- `pyyaml` — YAML frontmatter parsing

### Pipeline
- `edge-tts` — Free text-to-speech (MVP)
- `Pillow` — Image processing and text rendering
- `aiofiles` — Async file operations

### Integrations
- `google-api-python-client` — YouTube Data API
- `google-auth-oauthlib` — YouTube OAuth

### Development
- `pytest` — Testing
- `ruff` — Linting and formatting

### GPU (AAU AI-LAB cluster)
- `f5-tts` — State-of-the-art TTS (flow matching, voice cloning)
- `torch` — PyTorch for GPU inference
- `torchaudio` — Audio processing

### Optional (Phase 3+)
- `elevenlabs` — Premium TTS (commercial alternative)
- `fal-client` — Flux image generation via fal.ai
- `litellm` — Multi-provider LLM abstraction
- `redis` + `rq` — Message queue for scaling

## Why NOT CrewAI / AutoGen / LangGraph

These frameworks were considered and rejected:

1. **Abstraction overhead** — They obscure what's happening, making debugging harder
2. **Opinionated communication** — Their message passing conflicts with our Obsidian-native file-based approach
3. **Rapid breaking changes** — These frameworks evolve fast, creating upgrade burden
4. **Unnecessary** — Claude API with well-crafted system prompts + our thin agent_base.py (~200 lines) gives us full control
5. **Lock-in** — We want to swap LLM providers freely; frameworks often couple to specific providers

Our approach: thin custom abstractions that we fully understand and control.

## Why Python over TypeScript

- Superior media processing ecosystem (Pillow, ffmpeg wrappers, audio libraries)
- Better AI/ML library support
- edge-tts and most TTS libraries are Python-first
- ffmpeg subprocess calls work the same, but Python has better data processing for timestamps, metadata, etc.
- The Obsidian integration is file-based, so language doesn't matter for that part
