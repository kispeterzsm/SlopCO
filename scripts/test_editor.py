#!/usr/bin/env python
"""Smoke-test the editor module end-to-end via PipelineRunner.

Runs voiceover → visuals → editor against the test-channel and produces
`output/test-channel/{video_id}/editor/final.mp4`.

By default this uses a canned script so it doesn't touch the Claude API.
To exercise the full pipeline including the scriptwriter, pass --full.

Run inside the Docker container:

    docker compose run --rm slopco python scripts/test_editor.py

Or on the host (requires ffmpeg + venv active):

    python scripts/test_editor.py
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.pipeline.runner import PipelineRunner  # noqa: E402
from src.pipeline.scriptwriter.providers import parse_visual_cues  # noqa: E402

CANNED_SCRIPT = """\
Hello and welcome to the SlopCO test channel.
[VISUAL: show a smiling robot waving]
This is a smoke test of the editor module.
[VISUAL: show a film strip with images flowing by]
If you see burned-in subtitles and hear narration, the pipeline centerpoint works end to end.
[VISUAL: show a green check mark]
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full",
        action="store_true",
        help="Run the full pipeline including the scriptwriter (hits the Claude API).",
    )
    parser.add_argument(
        "--topic",
        default="Editor smoke test",
        help="Topic passed to the scriptwriter (only used with --full).",
    )
    parser.add_argument(
        "--keywords",
        default="",
        help="Comma-separated keywords passed to the scriptwriter.",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=None,
        help=(
            "Target duration in seconds for the generated script "
            "(only used with --full). Overrides channel config."
        ),
    )
    parser.add_argument(
        "--scriptwriter",
        default=None,
        help="Override the scriptwriter provider from channel config (e.g. 'gemini').",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=(
            "Override the scriptwriter model (e.g. 'gemini-2.5-flash'). "
            "If omitted but --scriptwriter=gemini is passed, defaults to 'gemini-2.5-flash'."
        ),
    )
    args = parser.parse_args()

    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]

    runner = PipelineRunner(channel_id="test-channel")

    if args.full:
        if args.scriptwriter:
            runner.channel_config.pipeline.scriptwriter = args.scriptwriter
        # Pick a sensible default model when the provider is switched away from claude.
        sw_cfg = runner.channel_config.pipeline.scriptwriter_config
        if args.model:
            sw_cfg["model"] = args.model
        elif args.scriptwriter == "gemini" and "claude" in str(sw_cfg.get("model", "")):
            sw_cfg["model"] = "gemini-2.5-flash"
        if args.duration is not None:
            sw_cfg["target_duration_seconds"] = args.duration
            # ~150 wpm speech, plus visual cues and title overhead — budget tokens liberally.
            sw_cfg["max_tokens"] = max(
                int(sw_cfg.get("max_tokens", 1000)),
                args.duration * 20,
            )
            # Strip the "smoke test" style hint so longer scripts don't get clipped.
            sw_cfg.pop("style_notes", None)

        ctx = runner.build_context(topic=args.topic, keywords=keywords)
        result = runner.run(ctx)
    else:
        ctx = runner.build_context(
            topic=args.topic,
            keywords=keywords or ["test", "editor"],
            script=CANNED_SCRIPT,
        )
        ctx.visual_cues = parse_visual_cues(CANNED_SCRIPT)
        result = runner.run(ctx, module_names=["voiceover", "visuals", "editor"])

    print()
    print(f"video_id:    {ctx.video_id}")
    print(f"audio:       {result.voiceover_path}")
    print(f"visuals:     {len(result.visual_paths or [])} images")
    print(f"final video: {result.final_video_path}")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    main()
