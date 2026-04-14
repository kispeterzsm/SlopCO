"""Pipeline runner — the centerpoint that orchestrates modules against a channel.

Loads a channel config from the vault, builds a PipelineContext, and runs
a sequence of named modules against it. Modules are looked up in a small
registry populated at import time.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from src.core.config import default_vault_root, load_channel_config
from src.pipeline.base import PipelineContext, PipelineModule

logger = logging.getLogger(__name__)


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
    from src.pipeline.voiceover.module import VoiceoverModule
    register_module("voiceover", VoiceoverModule)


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
        self.channel_config = load_channel_config(channel_id, vault_root=self.vault_root)
        self.output_dir = output_dir or (self.vault_root / "output" / channel_id)

    def build_context(
        self,
        topic: str,
        keywords: list[str],
        *,
        video_id: str | None = None,
        script: str | None = None,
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
        )

    def run(
        self,
        module_names: list[str],
        context: PipelineContext,
    ) -> PipelineContext:
        """Run the named modules in sequence, threading the context through."""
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
