---
tags: [pipeline, module, scriptwriter]
module: scriptwriter
status: spec
---

# Scriptwriter Module

## Purpose

Generate a video script from a topic, using the channel's style guide and relevant research.

## Interface

- **Input:** `PipelineContext` with `topic`, `keywords`, `channel_config`
- **Output:** Updated context with `script` (markdown string) and `visual_cues` (parsed list)

## Script Format

The script is markdown with embedded visual cues:

```markdown
# 5 Python Tips You Need to Know

[VISUAL: Animated Python logo on dark background]

Have you ever wondered why some Python developers seem to write code twice as fast 
as everyone else? Today I'm going to share five tips that will level up your Python game.

[VISUAL: Split screen showing messy code vs clean code]

## Tip 1: Use List Comprehensions

Instead of writing a for loop to build a list...

[VISUAL: Code snippet showing for loop transforming into list comprehension]

...you can use a list comprehension to do it in one line.
```

The `[VISUAL: description]` markers are parsed by the Visuals module to generate images.

## Providers

| Provider | Description | Cost |
|----------|-------------|------|
| `claude` | Uses Claude API to generate scripts | Per-token |
| `openai` | Uses GPT API | Per-token |

## Configuration (in Channel Config)

```yaml
scriptwriter: claude
scriptwriter_config:
  model: claude-sonnet-4-6
  max_tokens: 4000
  style_notes: "Casual, energetic tone. Use analogies. Target length: 8-10 minutes."
```

## Prompt Engineering

The scriptwriter prompt should include:
1. Channel style guide from Channel Config
2. Topic and target keywords
3. Relevant research from `02-Research/` (if available)
4. Instructions for visual cue placement
5. Target video length (converted to approximate word count)

## Quality Criteria

- Script length matches target video duration (~150 words per minute)
- At least one `[VISUAL]` cue per 30 seconds of content
- Includes hook in first 30 seconds
- Includes call-to-action at the end
- Natural, conversational tone (not robotic)

## MVP Implementation

Use Claude API with a well-crafted prompt. No complex RAG or fine-tuning needed for MVP.
