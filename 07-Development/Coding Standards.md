---
tags: [development, standards]
---

# Coding Standards

All code in `src/` must follow these standards. Developer agents: read this before writing any code.

## Python Style

- **Version:** Python 3.12+
- **Formatter:** `ruff format`
- **Linter:** `ruff check`
- **Type hints:** Required on all public functions
- **Docstrings:** Required on all public classes and functions (Google style)
- **Line length:** 100 characters max

## Project Structure

```
src/
├── __init__.py
├── core/           # Framework code used by everything
├── agents/         # Agent implementations
├── pipeline/       # Pipeline modules
├── integrations/   # External service wrappers
└── cli.py          # Entry point
```

- Mirror `src/` structure in `tests/` (e.g., `tests/test_pipeline/test_scriptwriter.py`)
- One class per file for major components
- Shared types and utilities in `src/core/`

## Pipeline Modules

Every pipeline module must:

```python
from src.pipeline.base import PipelineModule, PipelineContext

class MyModule(PipelineModule):
    @property
    def name(self) -> str:
        return "my-module"

    def validate_input(self, context: PipelineContext) -> bool:
        """Check prerequisites. Return False if this module can't run."""
        return context.some_required_field is not None

    def execute(self, context: PipelineContext) -> PipelineContext:
        """Do the work. Return updated context."""
        # ... implementation ...
        context.output_field = result
        return context
```

Rules:
- **Stateless** — all state lives in `PipelineContext` or the vault
- **Validate before execute** — `validate_input()` must catch missing prerequisites
- **Return the context** — always return the updated `PipelineContext`
- **Log errors, don't swallow them** — raise exceptions for unrecoverable errors
- **Register in `registry.py`** — so the pipeline runner can find your module

## Provider Abstraction

External services must be abstracted behind interfaces:

```python
# Bad: direct API call in pipeline module
class Voiceover(PipelineModule):
    def execute(self, ctx):
        import edge_tts
        # ... directly using edge_tts ...

# Good: abstracted behind provider interface
class VoiceoverModule(PipelineModule):
    def __init__(self, provider: TTSProvider):
        self.provider = provider

    def execute(self, ctx):
        audio = self.provider.synthesize(ctx.script_text, ctx.voice_config)
        # ...
```

This lets us swap providers without touching the pipeline module.

## Configuration

- Load secrets from `.env` via `src/core/config.py`
- Load channel-specific config from `Channel Config.md` via `src/core/vault.py`
- Use Pydantic models for validation
- Never hardcode API keys, paths to external services, or channel-specific settings

## Error Handling

- Let exceptions propagate — don't catch and silently continue
- Log errors with context (what was being attempted, what failed)
- Retry transient errors (network timeouts) up to 3 times with backoff
- Pipeline runner catches exceptions from modules and logs the failure

## Testing

- Use `pytest`
- Mock external services (LLM calls, TTS APIs, image generation)
- Don't mock the vault — use a temporary directory with real files
- Test the happy path + key error cases
- Run `pytest` before marking any task as done

## Git Conventions

- Commit messages: `<type>: <description>` (e.g., `feat: add edge-tts voiceover module`)
- Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`
- One logical change per commit
- Don't commit `.env`, `output/`, or `__pycache__/`
