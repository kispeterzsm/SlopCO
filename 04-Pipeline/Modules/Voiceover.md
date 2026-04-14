---
tags: [pipeline, module, voiceover]
module: voiceover
status: implemented
---

# Voiceover Module

## Purpose

Convert script text to speech audio with word-level timestamps for syncing visuals.

## Interface

- **Input:** `PipelineContext` with `script` (text, may contain `[VISUAL: ...]` markers)
- **Output:** Updated context with `voiceover_path` (audio file) and `voiceover_timestamps`

## Timestamp Format

```python
[
    {"word": "Have", "start": 0.0, "end": 0.15},
    {"word": "you", "start": 0.15, "end": 0.25},
    {"word": "ever", "start": 0.25, "end": 0.45},
    ...
]
```

Timestamps enable:
- Subtitle generation (burned into video)
- Visual cue timing (sync image transitions to narration)

## Providers

| Provider | Quality | Cost | GPU | Timestamps | Notes |
|----------|---------|------|-----|------------|-------|
| `f5-tts` | **SOTA** | Free (local) | **Required** | Estimated (use whisperx for precise) | Flow-matching TTS, near-human quality, voice cloning from ~10s reference |
| `edge-tts` | Good | Free | No | Native (WordBoundary events) | Microsoft Edge TTS, no API key, good for dev/testing |

### F5-TTS (Production — State of the Art)

- **Model:** F5-TTS (flow matching architecture)
- **License:** MIT
- **Quality:** Near-human naturalness, excellent prosody
- **Voice cloning:** Zero-shot from ~10 second reference audio clip
- **Requirements:** GPU with 8GB+ VRAM (runs on [[AAU AI-LAB]] cluster)
- **GitHub:** `SWivid/F5-TTS`
- **Timestamps:** Estimated proportionally; for precise word-level timing, run whisperx forced alignment as post-processing

### edge-tts (Development Fallback)

- **Quality:** Good enough for previews and testing
- **Timestamps:** Native word-level from Microsoft's WordBoundary events
- **No GPU needed** — synthesis happens server-side
- **Install:** `pip install edge-tts`

## Configuration

### F5-TTS (high quality, GPU cluster)

```yaml
voiceover: f5-tts
voiceover_config:
  reference_audio: "assets/voices/narrator.wav"
  reference_text: ""  # auto-transcribed if empty
  speed: 1.0
```

### edge-tts (free, no GPU)

```yaml
voiceover: edge-tts
voiceover_config:
  voice: en-US-GuyNeural
  speed: "+10%"
```

## Processing Steps

1. Strip `[VISUAL: ...]` markers from script to get narration text
2. Resolve TTS provider from channel config
3. Build voice configuration (voice ID, speed, reference audio)
4. Synthesize audio via provider
5. Collect word-level timestamps
6. Save audio file and timestamps to `output/{channel}/{video-id}/`
7. Attach paths to `PipelineContext`

## Code

- **Module:** `src/pipeline/voiceover/module.py` — `VoiceoverModule`
- **Provider interface:** `src/pipeline/voiceover/providers.py` — `TTSProvider`, `TTSResult`
- **F5-TTS provider:** `src/pipeline/voiceover/f5_tts.py` — `F5TTSProvider`
- **edge-tts provider:** `src/pipeline/voiceover/edge_tts_provider.py` — `EdgeTTSProvider`
- **SLURM integration:** `src/integrations/slurm.py` — batch script generation for [[AAU AI-LAB]]
- **Tests:** `tests/test_pipeline/test_voiceover.py`

## GPU Cluster (AAU AI-LAB)

For production quality, F5-TTS runs on the AAU AI-LAB GPU cluster via SLURM:

1. Build Singularity container with F5-TTS + PyTorch
2. Upload reference voice audio to cluster
3. Submit job via `src/integrations/slurm.py`
4. Collect output WAV + timestamps JSON

See [[AAU AI-LAB]] for cluster access and SLURM usage.
