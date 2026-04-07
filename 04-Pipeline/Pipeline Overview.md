---
tags: [pipeline, architecture]
---

# Pipeline Overview

## Architecture

The video pipeline is a chain of **modular, swappable modules**. Each module implements a common interface and transforms a shared `PipelineContext` object.

```
TopicSelector → Scriptwriter → Voiceover → VisualGenerator → MusicSelector → VideoEditor → ThumbnailGenerator → Uploader
```

## Core Concepts

### PipelineContext

A data object that flows through all modules, accumulating artifacts:

```python
@dataclass
class PipelineContext:
    channel_id: str
    video_id: str
    topic: str
    keywords: list[str]
    script: str | None = None
    voiceover_path: Path | None = None
    voiceover_timestamps: list[dict] | None = None  # word-level timing
    visual_cues: list[dict] | None = None            # parsed from script
    visual_paths: list[Path] | None = None
    music_path: Path | None = None
    final_video_path: Path | None = None
    thumbnail_path: Path | None = None
    metadata: dict = field(default_factory=dict)      # title, description, tags
    output_dir: Path
    channel_config: dict                               # loaded from Channel Config.md
```

### PipelineModule Interface

```python
class PipelineModule(ABC):
    @abstractmethod
    def execute(self, context: PipelineContext) -> PipelineContext:
        """Process the context and return updated context."""
        ...

    @abstractmethod
    def validate_input(self, context: PipelineContext) -> bool:
        """Check if this module can run with the given context."""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Module name for logging and registry."""
        ...
```

### Registry Pattern

Each module type can have multiple implementations (providers). The channel config selects which one to use:

```python
# Registry maps provider names to implementations
VOICEOVER_PROVIDERS = {
    "edge-tts": EdgeTTSVoiceover,
    "elevenlabs": ElevenLabsVoiceover,
}

# Channel config selects the provider:
# voiceover: edge-tts
```

This means different channels can use different TTS voices, image generators, etc.

## Pipeline Runner

The runner:
1. Loads channel config from `03-Channels/{channel}/Channel Config.md`
2. Creates a `PipelineContext` with the topic and config
3. Resolves each module from the registry based on channel config
4. Runs modules in sequence, passing context through each
5. Logs the run to `06-Logs/pipeline-runs/`
6. Saves all artifacts to `output/{channel}/{video-id}/`

## Module Specs

Detailed specifications for each module are in `04-Pipeline/Modules/`:
- [[Scriptwriter]]
- [[Voiceover]]
- [[Visuals]]
- [[Editor]]
- [[Thumbnail]]
- [[Uploader]]

## See Also

- [[Video Production Workflow]] — Business process view
- [[Development Roadmap]] — Build order
- [[Architecture]] — Full system architecture
