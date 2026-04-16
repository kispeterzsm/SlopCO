"""SlopCO CLI — pipeline orchestration entrypoint.

Invoke as: python -m src.cli pipeline run --topic "..." --channel <channel-id>
"""

from __future__ import annotations

import argparse
import logging
import sys

from pydantic import ValidationError

from src.pipeline.runner import PipelineRunner


def _parse_keywords(raw: str | None) -> list[str]:
    """Parse a comma-separated keywords string into a list, dropping blanks."""
    if not raw:
        return []
    return [k.strip() for k in raw.split(",") if k.strip()]


def _parse_only(raw: str | None) -> list[str] | None:
    """Parse --only into a module-name list, or None if unset/empty."""
    if not raw:
        return None
    parsed = [m.strip() for m in raw.split(",") if m.strip()]
    return parsed or None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.cli",
        description="SlopCO AI-managed content pipeline CLI",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable debug logging"
    )

    top = parser.add_subparsers(dest="command", required=True)

    pipeline = top.add_parser("pipeline", help="Pipeline commands")
    pipeline_sub = pipeline.add_subparsers(dest="pipeline_command", required=True)

    run = pipeline_sub.add_parser("run", help="Run the full pipeline for a topic")
    run.add_argument("--topic", required=True, help="Video topic / title seed")
    run.add_argument(
        "--channel", required=True, help="Channel id (folder under 03-Channels/)"
    )
    run.add_argument(
        "--keywords", default=None, help="Comma-separated keywords (optional)"
    )
    run.add_argument(
        "--video-id", default=None, help="Override auto-generated video id"
    )
    run.add_argument(
        "--only",
        default=None,
        help="Comma-separated module names; overrides channel config resolution",
    )
    return parser


def _cmd_pipeline_run(args: argparse.Namespace) -> int:
    try:
        runner = PipelineRunner(channel_id=args.channel)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except ValidationError as e:
        print(f"error: channel config is malformed: {e}", file=sys.stderr)
        return 2

    ctx = runner.build_context(
        topic=args.topic,
        keywords=_parse_keywords(args.keywords),
        video_id=args.video_id,
    )
    only = _parse_only(args.only)

    print(
        f"[slopco] channel={ctx.channel_id} video_id={ctx.video_id} topic={ctx.topic!r}"
    )
    if only:
        print(f"[slopco] running modules (override): {', '.join(only)}")
    else:
        print(
            f"[slopco] running modules (from config): {', '.join(runner.resolve_modules())}"
        )

    try:
        result = runner.run(ctx, module_names=only)
    except RuntimeError as e:
        if "is not available" in str(e):
            print(f"Skipping: {e}", file=sys.stderr)
            return 3
        print(f"error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print()
    print("[slopco] done")
    print(f"  output dir:    {result.output_dir}")
    if result.script:
        print(f"  script:        {len(result.script)} chars")
    if result.voiceover_path:
        print(f"  voiceover:     {result.voiceover_path}")
    if result.visual_paths:
        print(f"  visuals:       {len(result.visual_paths)} images")
    if result.final_video_path:
        print(f"  final video:   {result.final_video_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if args.command == "pipeline" and args.pipeline_command == "run":
        return _cmd_pipeline_run(args)
    parser.error(f"unknown command: {args.command}")
    return 2  # unreachable — parser.error raises SystemExit


if __name__ == "__main__":
    raise SystemExit(main())
