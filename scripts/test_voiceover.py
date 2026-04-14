#!/usr/bin/env python
"""Smoke-test the voiceover module end-to-end via PipelineRunner.

Run from project root:

    source .venv/bin/activate
    python scripts/test_voiceover.py

Produces: output/test-channel/{video_id}/voiceover.mp3
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pipeline.runner import PipelineRunner  # noqa: E402

TEST_SCRIPT = """\
Hello and welcome to the SlopCO test channel.
[VISUAL: show a smiling robot]
This is a CPU-only smoke test of the voiceover module using edge-tts.
If you can hear this, the pipeline centerpoint works.
"""


def main() -> None:
    runner = PipelineRunner(channel_id="test-channel")
    ctx = runner.build_context(
        topic="Centerpoint smoke test",
        keywords=["test", "voiceover"],
        script=TEST_SCRIPT,
    )
    result = runner.run(["voiceover"], ctx)

    print()
    print(f"audio:  {result.voiceover_path}")
    print(f"words:  {len(result.voiceover_timestamps or [])}")
    print("first timestamps:")
    for ts in (result.voiceover_timestamps or [])[:5]:
        print(f"  {ts['start']:5.2f}s - {ts['end']:5.2f}s  {ts['word']}")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    main()
