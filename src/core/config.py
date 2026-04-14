"""Channel config loading.

Loads `03-Channels/{channel_id}/Channel Config.md` into the dict shape
that PipelineModules consume (see src/pipeline/voiceover/module.py).
"""

from __future__ import annotations

from pathlib import Path

from src.core.vault import extract_yaml_block, read_note


def default_vault_root() -> Path:
    """Project root — two levels up from this file (src/core/config.py)."""
    return Path(__file__).resolve().parents[2]


def load_channel_config(channel_id: str, vault_root: Path | None = None) -> dict:
    """Load a channel's Channel Config.md into a dict.

    Merges frontmatter fields with the `pipeline` block parsed from the
    markdown body. The returned dict always has a `pipeline` key and a
    `channel_id` key.
    """
    vault = vault_root or default_vault_root()
    config_path = vault / "03-Channels" / channel_id / "Channel Config.md"
    if not config_path.exists():
        raise FileNotFoundError(f"Channel config not found: {config_path}")

    frontmatter, body = read_note(config_path)
    pipeline = extract_yaml_block(body, required_key="pipeline")["pipeline"]

    config = dict(frontmatter)
    config["channel_id"] = channel_id
    config["pipeline"] = pipeline
    return config
