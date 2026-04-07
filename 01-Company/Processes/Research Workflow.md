---
tags: [company, process, research]
---

# Research Workflow

## When Research Happens

- **Manager assigns a task** — e.g., "Research TTS services"
- **Developer needs info** — e.g., "What's the best Python ffmpeg wrapper?"
- **Channel manager needs trends** — e.g., "What topics are trending in tech reviews?"
- **Proactive discovery** — Research agents can propose research topics

## Process

```
1. Task Created
   └── Manager creates task in 05-Tasks/Backlog/
   └── Assigns to Research department

2. Scoping
   └── Research agent reads the task
   └── Checks 02-Research/ for existing related work
   └── Defines research questions

3. Investigation
   └── Web search, documentation review, testing
   └── Collect data, pricing, features, limitations

4. Documentation
   └── Use [[Research Note]] template
   └── Include comparison tables, pros/cons, sources
   └── Save to appropriate subfolder in 02-Research/

5. Recommendation
   └── Provide clear recommendation with rationale
   └── Consider MVP tier (free/cheap) and production tier (best quality)
   └── Note integration complexity

6. Completion
   └── Move task to 05-Tasks/Done/
   └── Notify Manager AI
   └── Log action in 06-Logs/agent-runs/
```

## Research Output Structure

Every research note should include:
- **Summary** — What was researched and why
- **Comparison Table** — Side-by-side feature/price comparison
- **Detailed Analysis** — Per-option deep dive
- **Recommendation** — Clear pick with reasoning
- **Sources** — Links to documentation, reviews, benchmarks
- **Next Steps** — What to do with this research (e.g., "Developer should integrate X")
