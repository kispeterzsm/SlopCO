"""SlopCO CLI — pipeline orchestration entrypoint.

Invoke as: python -m src.cli pipeline run --topic "..." --channel <channel-id>
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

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


def _load_sources(path_str: str | None) -> list[dict] | None:
    """Load research sources from a JSON file.

    File must contain an array of `{"title": str, "url": str}` objects. Both
    fields are required and must be non-empty strings. Returns None when
    `path_str` is unset.
    """
    if not path_str:
        return None
    path = Path(path_str)
    if not path.exists():
        raise ValueError(f"sources file not found: {path}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"sources file is not valid JSON: {path}: {exc}") from exc

    if not isinstance(data, list):
        raise ValueError(
            f"sources file must contain a JSON array of objects: {path}"
        )

    sources: list[dict] = []
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError(
                f"sources[{i}] in {path} must be an object, got {type(entry).__name__}"
            )
        title = entry.get("title")
        url = entry.get("url")
        if not isinstance(title, str) or not title.strip():
            raise ValueError(
                f"sources[{i}] in {path} is missing a non-empty 'title' string"
            )
        if not isinstance(url, str) or not url.strip():
            raise ValueError(
                f"sources[{i}] in {path} is missing a non-empty 'url' string"
            )
        sources.append({"title": title.strip(), "url": url.strip()})
    return sources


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
    run.add_argument(
        "--sources",
        default=None,
        help=(
            "Path to a JSON file containing research sources as an array of "
            '{"title": "...", "url": "..."} objects. Sources are passed to the '
            "scriptwriter as background context and included in the YouTube "
            "description as a Sources section."
        ),
    )
    # --- youtube subcommand ---
    youtube = top.add_parser("youtube", help="YouTube commands")
    youtube_sub = youtube.add_subparsers(dest="youtube_command", required=True)

    youtube_sub.add_parser("auth", help="Run OAuth2 setup to get a refresh token")

    yt_analytics = youtube_sub.add_parser("analytics", help="Fetch video/channel analytics")
    yt_analytics.add_argument(
        "--video", default=None, help="YouTube video ID to fetch analytics for"
    )
    yt_analytics.add_argument(
        "--channel", default=None, help="Channel id to fetch and save analytics for"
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

    try:
        sources = _load_sources(args.sources)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    ctx = runner.build_context(
        topic=args.topic,
        keywords=_parse_keywords(args.keywords),
        video_id=args.video_id,
        sources=sources,
    )
    only = _parse_only(args.only)

    print(
        f"[slopco] channel={ctx.channel_id} video_id={ctx.video_id} topic={ctx.topic!r}"
    )
    if sources:
        print(f"[slopco] sources: {len(sources)} loaded")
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
    if result.thumbnail_path:
        print(f"  thumbnail:     {result.thumbnail_path}")
    if result.final_video_path:
        print(f"  final video:   {result.final_video_path}")
    if result.metadata.get("youtube_url"):
        print(f"  youtube url:   {result.metadata['youtube_url']}")
    return 0


def _cmd_youtube_auth(args: argparse.Namespace) -> int:
    from src.core.config import load_env
    from src.pipeline.uploader.auth import run_oauth_flow, verify_credentials

    load_env()

    print("Starting YouTube OAuth2 flow...")
    print("A browser window will open for authorization.\n")

    try:
        refresh_token = run_oauth_flow()
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    print(f"\nSuccess! Add this to your .env file:\n")
    print(f"    YOUTUBE_REFRESH_TOKEN={refresh_token}\n")

    try:
        info = verify_credentials(refresh_token)
        print(f"Verified: channel '{info['channel_name']}' ({info['channel_id']})")
    except Exception as e:
        print(f"Warning: could not verify: {e}")

    return 0


def _cmd_youtube_analytics(args: argparse.Namespace) -> int:
    from src.core.config import load_channel_config, load_env
    from src.pipeline.uploader.analytics import (
        fetch_channel_analytics,
        fetch_video_analytics,
        save_analytics_report,
    )

    load_env()

    # Resolve per-channel refresh token env var
    token_env = "YOUTUBE_REFRESH_TOKEN"
    if args.channel:
        try:
            cfg = load_channel_config(args.channel)
            token_env = (cfg.pipeline.uploader_config or {}).get(
                "youtube_refresh_token_env", token_env
            )
        except FileNotFoundError:
            pass  # channel dir may not exist yet; use default

    if args.video:
        try:
            data = fetch_video_analytics(args.video, refresh_token_env=token_env)
        except Exception as e:
            print(f"Error fetching analytics: {e}", file=sys.stderr)
            return 1

        print(f"Video: {data['title']}")
        print(f"  Views:    {data['views']:,}")
        print(f"  Likes:    {data['likes']:,}")
        print(f"  Comments: {data['comments']:,}")

        if args.channel:
            path = save_analytics_report(args.channel, args.video, data)
            print(f"  Report:   {path}")

        return 0

    if args.channel:
        # Without --video, show channel-level stats
        try:
            data = fetch_channel_analytics(refresh_token_env=token_env)
        except Exception as e:
            print(f"Error fetching analytics: {e}", file=sys.stderr)
            return 1

        print(f"Channel: {data['channel_name']}")
        print(f"  Subscribers: {data['subscribers']:,}")
        print(f"  Total views: {data['total_views']:,}")
        print(f"  Videos:      {data['video_count']:,}")
        return 0

    print("Error: specify --video <id> or --channel <id>", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if args.command == "pipeline" and args.pipeline_command == "run":
        return _cmd_pipeline_run(args)
    if args.command == "youtube":
        if args.youtube_command == "auth":
            return _cmd_youtube_auth(args)
        if args.youtube_command == "analytics":
            return _cmd_youtube_analytics(args)
    parser.error(f"unknown command: {args.command}")
    return 2  # unreachable — parser.error raises SystemExit


if __name__ == "__main__":
    raise SystemExit(main())
