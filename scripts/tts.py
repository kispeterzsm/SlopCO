#!/usr/bin/env python
"""Turn a .txt file into a voiceover .mp3 via the pipeline centerpoint.

Usage:
    python scripts/tts.py <path/to/script.txt> [--channel CHANNEL]

Defaults to --channel test-channel (edge-tts, CPU-only).
Output lands in output/{channel}/{timestamp}/voiceover.mp3 and the path
is printed to stdout on success.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pipeline.runner import PipelineRunner  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize voiceover from a text file.")
    parser.add_argument("script_file", type=Path, help="Path to a .txt file containing the script.")
    parser.add_argument(
        "--channel",
        default="test-channel",
        help="Channel id under 03-Channels/ (default: test-channel).",
    )
    parser.add_argument(
        "--topic",
        default="Ad-hoc tts run",
        help="Topic tag written to context metadata.",
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Suppress info logging; only print the output path.",
    )
    args = parser.parse_args()

    if not args.script_file.exists():
        parser.error(f"script file not found: {args.script_file}")

    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    script = args.script_file.read_text(encoding="utf-8")

    runner = PipelineRunner(channel_id=args.channel)
    ctx = runner.build_context(
        topic=args.topic,
        keywords=[],
        script=script,
    )
    result = runner.run(["voiceover"], ctx)

    print(result.voiceover_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
