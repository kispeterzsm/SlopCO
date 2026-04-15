"""Tests for src/core/config.py — uses the real test-channel file."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.core.config import ChannelConfig, load_channel_config, load_env


def test_load_test_channel():
    config = load_channel_config("test-channel")
    assert isinstance(config, ChannelConfig)
    assert config.channel_id == "test-channel"
    assert config.channel_name == "SlopCO Test Channel"
    assert config.pipeline.voiceover == "edge-tts"
    assert config.pipeline.voiceover_config["voice"] == "en-US-AndrewMultilingualNeural"


def test_missing_channel_raises():
    with pytest.raises(FileNotFoundError):
        load_channel_config("does-not-exist")


def test_load_env_reads_file(tmp_path: Path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("SLOPCO_TEST_VAR=hello\n", encoding="utf-8")
    monkeypatch.delenv("SLOPCO_TEST_VAR", raising=False)

    load_env(vault_root=tmp_path)
    assert os.environ.get("SLOPCO_TEST_VAR") == "hello"


def test_load_env_missing_file_is_noop(tmp_path: Path):
    load_env(vault_root=tmp_path)  # no .env in tmp_path, should not raise


def test_channel_config_validation_rejects_bad_pipeline():
    with pytest.raises(ValidationError):
        ChannelConfig(channel_id="x", channel_name="y", pipeline="not a dict")


def test_pipeline_voiceover_defaults_to_edge_tts():
    config = ChannelConfig(channel_id="x", channel_name="y", pipeline={})
    assert config.pipeline.voiceover == "edge-tts"
    assert config.pipeline.scriptwriter is None
