# SlopCO — AI-Managed Content Company

You are working inside the SlopCO Obsidian vault. This is an AI-managed company that produces faceless YouTube content at scale. The vault serves as both the knowledge base and the operational system — every agent reads from and writes to this vault.

## Vault Structure

| Folder | Purpose |
|--------|---------|
| `00-Dashboard/` | Command center. `Inbox.md` receives user instructions. `Dashboard.md` is the home page. |
| `01-Company/` | Company vision, org chart, department SOPs, and process documentation. |
| `02-Research/` | Research output organized by Tools, Topics, and Findings. |
| `03-Channels/` | One subfolder per YouTube channel. `_template/` is the scaffold for new channels. |
| `04-Pipeline/` | Video pipeline architecture and per-module specifications. |
| `05-Tasks/` | Task tracking. Each task is a markdown file with YAML frontmatter. |
| `06-Logs/` | Agent run logs and pipeline run logs. |
| `07-Development/` | Technical architecture, tech stack, development roadmap, coding standards. |
| `Templates/` | Obsidian Templater templates for creating new notes. |
| `output/` | Generated media (gitignored). |

## Agent Hierarchy

```
User (via Inbox.md or CLI)
  └── Manager AI
        ├── Research Agent(s)       → reads/writes 02-Research/
        ├── Developer Agent(s)      → reads 07-Development/, builds src/
        └── Channel Manager(s)      → manages 03-Channels/{channel}/
```

## Key Rules

1. **Read before writing.** Always check what exists before creating new files.
2. **Use wikilinks.** Reference other notes with `[[Note Name]]` so Obsidian's graph view works.
3. **YAML frontmatter.** All structured notes must have frontmatter (see Templates/).
4. **Log your actions.** Append to `06-Logs/agent-runs/` after completing any task.
5. **Follow department SOPs.** Read your department file in `01-Company/Departments/` before starting work.
6. **Task lifecycle.** Pick up tasks from `05-Tasks/Backlog/`, move to `In Progress/`, then `Done/`.
7. **Never hardcode secrets.** Use `.env` variables via `src/core/config.py`.
8. **Write for other agents.** Your documentation will be read by AI agents, not just humans. Be precise and structured.

## Development

- Read `07-Development/Development Roadmap.md` for what to build next.
- Read `07-Development/Architecture.md` for the technical design.
- Read `07-Development/Coding Standards.md` before writing code.
- All code goes in `src/`. All tests go in `tests/`.

## When in Doubt

- Check `01-Company/Vision & Goals.md` for the company mission.
- Check `01-Company/Processes/` for how workflows should operate.
- Ask the user via `00-Dashboard/Inbox.md` if something is ambiguous.
