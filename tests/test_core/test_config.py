"""Tests for src/core/config.py — uses the real test-channel file."""

from __future__ import annotations

import pytest

from src.core.config import load_channel_config


def test_load_test_channel():
    config = load_channel_config("test-channel")
    assert config["channel_id"] == "test-channel"
    assert config["channel_name"] == "SlopCO Test Channel"
    assert config["pipeline"]["voiceover"] == "edge-tts"
    assert config["pipeline"]["voiceover_config"]["voice"] == "en-US-GuyNeural"


def test_missing_channel_raises():
    with pytest.raises(FileNotFoundError):
        load_channel_config("does-not-exist")
