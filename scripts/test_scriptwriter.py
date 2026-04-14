#!/usr/bin/env python
"""Smoke-test the scriptwriter module end-to-end via PipelineRunner.

Run from project root:

    source .venv/bin/activate
    python scripts/test_scriptwriter.py

Honors whichever provider test-channel's Channel Config points at
(gemini by default). Prints the generated script and parsed cues.
Skips cleanly if the required API key is absent.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pipeline.runner import PipelineRunner  # noqa: E402


def main() -> int:
    runner = PipelineRunner(channel_id="test-channel")
    ctx = runner.build_context(
        topic="Why the pipeline centerpoint matters",
        keywords=["slopco", "pipeline", "smoke test"],
    )

    try:
        result = runner.run(ctx, ["scriptwriter"])
    except RuntimeError as e:
        if "is not available" in str(e):
            print(f"Skipping: {e}")
            return 0
        raise

    print()
    print("=" * 60)
    print("GENERATED SCRIPT")
    print("=" * 60)
    print(result.script)
    print()
    print("=" * 60)
    print(f"VISUAL CUES ({len(result.visual_cues or [])})")
    print("=" * 60)
    for cue in result.visual_cues or []:
        print(f"  [{cue['index']}] {cue['description']}")
    return 0


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    raise SystemExit(main())
