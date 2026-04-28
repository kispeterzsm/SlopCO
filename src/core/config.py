"""Channel config loading and environment setup.

Loads `03-Channels/{channel_id}/Channel Config.md` into a validated
ChannelConfig pydantic model, and handles .env loading for secrets.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

from src.core.vault import extract_yaml_block, read_note


def default_vault_root() -> Path:
    """Project root — two levels up from this file (src/core/config.py)."""
    return Path(__file__).resolve().parents[2]


def load_env(vault_root: Path | None = None) -> None:
    """Load .env from the vault root into os.environ.

    Idempotent. Existing environment variables are not overridden.
    """
    vault = vault_root or default_vault_root()
    env_path = vault / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=False)


class PipelineStepsConfig(BaseModel):
    """Per-channel pipeline step configuration.

    Each step names a provider (or None/"none" to skip), and carries a
    provider-specific config dict. Unknown step keys are allowed so new
    pipeline stages can land without a schema change.
    """

    model_config = ConfigDict(extra="allow")

    scriptwriter: str | None = None
    scriptwriter_config: dict = Field(default_factory=dict)
    voiceover: str | None = "edge-tts"
    voiceover_config: dict = Field(default_factory=dict)
    clips: str | None = None
    clips_config: dict = Field(default_factory=dict)
    visuals: str | None = None
    visuals_config: dict = Field(default_factory=dict)
    editor: str | None = None
    editor_config: dict = Field(default_factory=dict)
    thumbnail: str | None = None
    thumbnail_config: dict = Field(default_factory=dict)
    uploader: str | None = None
    uploader_config: dict = Field(default_factory=dict)


class ChannelConfig(BaseModel):
    """Validated channel configuration loaded from Channel Config.md."""

    model_config = ConfigDict(extra="allow")

    channel_id: str
    channel_name: str
    niche: str | None = None
    status: str = "active"
    pipeline: PipelineStepsConfig


def load_channel_config(channel_id: str, vault_root: Path | None = None) -> ChannelConfig:
    """Load and validate a channel's Channel Config.md.

    Merges frontmatter with the `pipeline` yaml block from the body and
    returns a validated ChannelConfig model. Raises FileNotFoundError if
    the config file doesn't exist, or pydantic ValidationError if the
    YAML is malformed.
    """
    vault = vault_root or default_vault_root()
    config_path = vault / "03-Channels" / channel_id / "Channel Config.md"
    if not config_path.exists():
        raise FileNotFoundError(f"Channel config not found: {config_path}")

    frontmatter, body = read_note(config_path)
    pipeline = extract_yaml_block(body, required_key="pipeline")["pipeline"]

    data = dict(frontmatter)
    data["channel_id"] = channel_id
    data["pipeline"] = pipeline
    return ChannelConfig(**data)
