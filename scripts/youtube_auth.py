#!/usr/bin/env python3
"""One-time YouTube OAuth2 setup script.

Run this once to obtain a refresh token, then add it to your .env file.

Usage:
    python scripts/youtube_auth.py

Prerequisites:
    1. Create a Google Cloud project
    2. Enable YouTube Data API v3
    3. Create OAuth 2.0 credentials (Desktop app type)
    4. Add YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET to .env
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.core.config import load_env  # noqa: E402
from src.pipeline.uploader.auth import run_oauth_flow, verify_credentials  # noqa: E402


def main() -> int:
    load_env()

    print("=" * 60)
    print("SlopCO YouTube OAuth2 Setup")
    print("=" * 60)
    print()
    print("This will open a browser window for you to authorize")
    print("SlopCO to upload videos to your YouTube channel.")
    print()

    try:
        refresh_token = run_oauth_flow()
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    print()
    print("Success! Add this to your .env file:")
    print()
    print(f"    YOUTUBE_REFRESH_TOKEN={refresh_token}")
    print()

    # Verify the token works
    try:
        info = verify_credentials(refresh_token)
        print(f"Verified: connected to channel '{info['channel_name']}' ({info['channel_id']})")
    except Exception as e:
        print(f"Warning: could not verify token: {e}")
        print("The token may still work — add it to .env and test with an upload.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
