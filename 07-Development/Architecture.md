---
tags: [development, architecture]
---

# System Architecture

## Overview

SlopCO is an AI-managed company that lives inside an Obsidian vault. The vault is both the knowledge base and the operational system. Agents read instructions, research, and configs from the vault, and write results, logs, and artifacts back to it.

## System Layers

```
┌─────────────────────────────────────────────┐
│              Human Interface                 │
│    Obsidian Vault (read/write markdown)      │
│    CLI (python -m src.cli)                   │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│              Agent Layer                     │
│    Manager AI → task decomposition           │
│    Research Agent → web research + docs      │
│    Developer Agent → code + tests            │
│    Channel Manager → content operations      │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│              Core Framework                  │
│    agent_base.py → agent lifecycle           │
│    message_bus.py → file-based task routing   │
│    vault.py → Obsidian read/write helpers    │
│    config.py → .env + vault config loading   │
│    llm_provider.py → LLM abstraction         │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│              Pipeline Layer                  │
│    base.py → PipelineModule + Context        │
│    registry.py → provider registration       │
│    scriptwriter / voiceover / visuals /       │
│    editor / thumbnail / uploader             │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│              Integrations                    │
│    youtube.py → YouTube Data API             │
│    tts.py → TTS provider abstraction         │
│    image_gen.py → image generation           │
│    affiliate.py → affiliate link management  │
└─────────────────────────────────────────────┘
```

## Communication: File-Based Message Bus

The filesystem is the primary communication channel. This is intentional:

1. **Every agent action is visible in Obsidian** — full transparency
2. **Git gives full history** — every change is tracked and reversible
3. **Humans can intervene** — edit any file to correct, redirect, or pause
4. **Zero infrastructure** — no Redis, no message queue, no database
5. **Latency is acceptable** — video production takes minutes, so seconds of polling delay is fine

### How it works:

- **Tasks** are markdown files in `05-Tasks/` with YAML frontmatter
- **Manager** watches `00-Dashboard/Inbox.md` for new instructions
- **Manager** creates task files and assigns them (sets `assigned_to` field)
- **Worker agents** poll `05-Tasks/` for tasks assigned to them
- **Workers** pick up tasks, execute, write results to vault, mark tasks done
- **All actions** are logged to `06-Logs/`

### Future scaling (optional):

If file polling becomes a bottleneck (unlikely at <100 tasks/day), add Redis pub/sub as a notification layer. The filesystem remains the source of truth; Redis just makes notification faster.

## Agent Runtime

Each agent is a Claude API call (or Claude Code subprocess) with:

1. **Role-specific system prompt** — loaded from `01-Company/Departments/{role}.md`
2. **Scoped vault access** — agents only read/write directories relevant to their role
3. **Task context** — the current task file provides the objective
4. **Tool access** — file read/write, web search (research agents), code execution (dev agents)

### Agent lifecycle:

```
1. Load system prompt from department SOP
2. Load current task from 05-Tasks/
3. Read relevant vault context
4. Execute task (LLM reasoning + tool use)
5. Write results to vault
6. Update task status
7. Log the run
```

## Vault Integration

The `src/core/vault.py` module provides helpers for reading/writing Obsidian notes:

```python
# Key functions:
read_note(path) -> (frontmatter: dict, body: str)
write_note(path, frontmatter: dict, body: str)
update_frontmatter(path, updates: dict)
append_to_note(path, content: str)
find_notes(folder, status=None, tag=None) -> list[Path]
create_from_template(template: Path, destination: Path, variables: dict)
```

All notes use YAML frontmatter + markdown body. This is both Obsidian-compatible and machine-parseable.

## Pipeline Architecture

See [[Pipeline Overview]] for details.

Key points:
- **Modular** — each step is a swappable module implementing `PipelineModule`
- **Registry pattern** — channel config selects which provider to use per module
- **Stateless modules** — all state lives in `PipelineContext`
- **Channel-specific config** — different channels can use different voices, styles, etc.

## Directory → Code Mapping

| Vault Directory | Code Module | Purpose |
|----------------|-------------|---------|
| `01-Company/Departments/` | `src/agents/` | Agent system prompts → agent implementations |
| `03-Channels/{ch}/Channel Config.md` | `src/core/config.py` | Channel config → pipeline parameters |
| `04-Pipeline/Modules/` | `src/pipeline/` | Module specs → module implementations |
| `05-Tasks/` | `src/core/message_bus.py` | Task files → task routing |
| `07-Development/` | `src/` (all) | Architecture docs → code structure |

## Security

- Secrets in `.env`, never in vault markdown
- `.env` is gitignored
- YouTube OAuth tokens are refreshed via `src/integrations/youtube.py`
- No secrets in agent system prompts
