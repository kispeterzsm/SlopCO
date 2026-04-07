---
tags: [company, org-chart]
---

# Org Chart

## Hierarchy

```
Human (CEO)
  │
  └── Manager AI (COO)
        │
        ├── Research Department
        │     └── Research Agent(s)
        │
        ├── Software Development Department
        │     └── Developer Agent(s)
        │
        └── Channel Management Department
              ├── Channel Manager: channel-alpha
              ├── Channel Manager: channel-beta
              └── ... (one per channel)
```

## Roles

### Human (CEO)
- Sets company direction and priorities
- Writes instructions in [[Inbox]]
- Approves major decisions (new channels, budget, strategy changes)
- Reviews output quality

### Manager AI (COO)
- **Primary interface** between the human and the company
- Reads [[Inbox]] for new instructions
- Decomposes instructions into actionable tasks
- Assigns tasks to appropriate departments
- Tracks progress across all departments
- Maintains the [[Activity Log]]
- Escalates blockers and decisions to the human
- **System prompt:** See [[01-Company/Departments/Research|Department SOPs]]

### Research Agent
- Investigates tools, techniques, trends, and competitors
- Produces structured documentation in `02-Research/`
- Benchmarks and compares options
- **Reports to:** Manager AI
- **SOP:** [[Research]]

### Developer Agent
- Builds and maintains the video pipeline (`src/`)
- Implements new modules based on research findings
- Writes tests and ensures code quality
- **Reports to:** Manager AI
- **SOP:** [[Software Development]]

### Channel Manager Agent
- One instance per YouTube channel
- Selects topics based on niche, trends, and past performance
- Writes scripts and triggers the video pipeline
- Manages content calendar and upload scheduling
- Tracks analytics and adjusts strategy
- **Reports to:** Manager AI
- **SOP:** [[Channel Management]]
