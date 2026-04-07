---
tags: [tasks]
---

# Task Tracking

Tasks are the unit of work in SlopCO. Each task is a markdown file with YAML frontmatter.

## Folders

| Folder | Purpose |
|--------|---------|
| `Backlog/` | Tasks waiting to be picked up |
| `In Progress/` | Tasks currently being worked on |
| `Done/` | Completed tasks (kept for history) |

## Task Format

Every task file must have this YAML frontmatter:

```yaml
---
id: task-YYYY-MM-DD-NNN
status: pending | assigned | in_progress | review | done | failed
assigned_to: manager | researcher | developer | {channel-name}
created_by: manager | human
priority: urgent | high | normal | low
depends_on: []
created: YYYY-MM-DDTHH:MM:SS
updated: YYYY-MM-DDTHH:MM:SS
tags: [task]
---
```

## Task Body

```markdown
## Objective
What needs to be done and why.

## Deliverables
- [ ] Specific deliverable 1
- [ ] Specific deliverable 2

## Context
Any background info, links to relevant research or specs.

## Agent Notes
_(agents append their progress notes here)_
```

## Lifecycle

1. **Created** — Manager creates task in `Backlog/` with status `pending`
2. **Assigned** — Manager sets `assigned_to` and status to `assigned`
3. **In Progress** — Agent moves file to `In Progress/`, sets status to `in_progress`
4. **Review** — Agent sets status to `review` if human review needed
5. **Done** — Agent moves file to `Done/`, sets status to `done`
6. **Failed** — If a task can't be completed, set status to `failed` with explanation

## Naming Convention

Task files: `{id}.md` (e.g., `task-2026-04-07-001.md`)

## Use the Template

Use [[Task]] template from `Templates/Task.md` when creating new tasks.
