"""Pipeline runner — the centerpoint that orchestrates modules against a channel.

Loads a channel config from the vault, builds a PipelineContext, and runs
a sequence of named modules against it. Modules are looked up in a small
registry populated at import time.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from src.core.config import default_vault_root, load_channel_config, load_env
from src.pipeline.base import PipelineContext, PipelineModule

logger = logging.getLogger(__name__)


# Canonical pipeline step order. Each entry is both a channel-config field
# name (on PipelineStepsConfig) and a registry key for the step's module.
# Modules that aren't registered yet are skipped with a warning — this lets
# the backfill land before scriptwriter/visuals/editor modules exist.
PIPELINE_ORDER = [
    "scriptwriter",
    "voiceover",
    "clips",
    "visuals",
    "editor",
    "thumbnail",
    "uploader",
]


# --- Module registry ---

_MODULES: dict[str, type[PipelineModule]] = {}


def register_module(name: str, cls: type[PipelineModule]) -> None:
    """Register a pipeline module class under a name."""
    _MODULES[name] = cls


def get_module(name: str) -> PipelineModule:
    """Instantiate a registered pipeline module."""
    if name not in _MODULES:
        available = ", ".join(sorted(_MODULES.keys())) or "(none)"
        raise ValueError(f"Unknown pipeline module '{name}'. Available: {available}")
    return _MODULES[name]()


def _register_defaults() -> None:
    from src.pipeline.clips.module import ClipsModule
    from src.pipeline.editor.module import EditorModule
    from src.pipeline.scriptwriter.module import ScriptwriterModule
    from src.pipeline.thumbnail.module import ThumbnailModule
    from src.pipeline.uploader.module import UploaderModule
    from src.pipeline.visuals.module import VisualsModule
    from src.pipeline.voiceover.module import VoiceoverModule
    register_module("scriptwriter", ScriptwriterModule)
    register_module("voiceover", VoiceoverModule)
    register_module("clips", ClipsModule)
    register_module("visuals", VisualsModule)
    register_module("editor", EditorModule)
    register_module("thumbnail", ThumbnailModule)
    register_module("uploader", UploaderModule)


_register_defaults()


# --- Runner ---


class PipelineRunner:
    """Centerpoint orchestrator.

    One instance per channel. Loads the channel config on construction,
    then can build contexts and run modules against them.
    """

    def __init__(
        self,
        channel_id: str,
        vault_root: Path | None = None,
        output_dir: Path | None = None,
    ) -> None:
        self.channel_id = channel_id
        self.vault_root = vault_root or default_vault_root()
        load_env(vault_root=self.vault_root)
        self.channel_config = load_channel_config(channel_id, vault_root=self.vault_root)
        self.output_dir = output_dir or (self.vault_root / "output" / channel_id)

    def build_context(
        self,
        topic: str,
        keywords: list[str],
        *,
        video_id: str | None = None,
        script: str | None = None,
        sources: list[dict] | None = None,
    ) -> PipelineContext:
        """Construct a fresh PipelineContext for one video run."""
        return PipelineContext(
            channel_id=self.channel_id,
            video_id=video_id or _generate_video_id(),
            topic=topic,
            keywords=keywords,
            output_dir=self.output_dir,
            channel_config=self.channel_config,
            script=script,
            sources=sources,
        )

    def resolve_modules(self) -> list[str]:
        """Derive the module list from channel config, in PIPELINE_ORDER.

        Skips steps whose provider is None or "none". Skips (with a warning)
        steps that are configured but not yet registered — this is MVP
        behavior to let voiceover-only runs work before scriptwriter and
        visuals modules land.
        """
        resolved: list[str] = []
        for step in PIPELINE_ORDER:
            provider = getattr(self.channel_config.pipeline, step, None)
            if provider is None or provider == "none":
                continue
            if step not in _MODULES:
                logger.warning(
                    "Step '%s' is configured (provider='%s') but no module is registered. Skipping.",
                    step,
                    provider,
                )
                continue
            resolved.append(step)
        return resolved

    def run(
        self,
        context: PipelineContext,
        module_names: list[str] | None = None,
    ) -> PipelineContext:
        """Run the named modules in sequence, threading the context through.

        If module_names is None, resolves the list from channel config via
        resolve_modules().
        """
        if module_names is None:
            module_names = self.resolve_modules()

        for name in module_names:
            module = get_module(name)
            if not module.validate_input(context):
                raise ValueError(
                    f"Module '{name}' validate_input failed for video {context.video_id}"
                )
            logger.info("Running module: %s", name)
            context = module.execute(context)
        return context


def _generate_video_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")
