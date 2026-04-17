"""YouTube OAuth2 setup utilities.

Handles the initial OAuth flow to obtain a refresh token, and verification
of existing credentials. Run once to get a refresh token for .env.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def run_oauth_flow(
    client_id: str | None = None,
    client_secret: str | None = None,
    port: int = 8080,
) -> str:
    """Run the OAuth2 installed-app flow and return the refresh token.

    Opens a browser for the user to grant consent, then exchanges the
    authorization code for tokens. Returns the refresh token string.

    Requires YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET from .env or args.
    """
    from google_auth_oauthlib.flow import InstalledAppFlow

    cid = client_id or os.getenv("YOUTUBE_CLIENT_ID")
    csecret = client_secret or os.getenv("YOUTUBE_CLIENT_SECRET")

    if not cid or not csecret:
        raise RuntimeError(
            "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET must be set in .env "
            "or passed as arguments. Create them at "
            "https://console.cloud.google.com/apis/credentials"
        )

    client_config = {
        "installed": {
            "client_id": cid,
            "client_secret": csecret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }

    flow = InstalledAppFlow.from_client_config(client_config, scopes=_SCOPES)
    credentials = flow.run_local_server(port=port, prompt="consent")

    refresh_token = credentials.refresh_token
    if not refresh_token:
        raise RuntimeError(
            "OAuth flow completed but no refresh token was returned. "
            "Try revoking access at https://myaccount.google.com/permissions "
            "and running again."
        )

    return refresh_token


def verify_credentials(refresh_token: str | None = None) -> dict:
    """Verify OAuth credentials by fetching the authenticated channel info.

    Returns a dict with channel_name and channel_id.
    """
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token = refresh_token or os.getenv("YOUTUBE_REFRESH_TOKEN")
    cid = os.getenv("YOUTUBE_CLIENT_ID")
    csecret = os.getenv("YOUTUBE_CLIENT_SECRET")

    if not all([token, cid, csecret]):
        raise RuntimeError("YouTube credentials not configured in .env")

    creds = Credentials(
        token=None,
        refresh_token=token,
        client_id=cid,
        client_secret=csecret,
        token_uri="https://oauth2.googleapis.com/token",
    )

    youtube = build("youtube", "v3", credentials=creds)
    response = youtube.channels().list(part="snippet", mine=True).execute()

    items = response.get("items", [])
    if not items:
        raise RuntimeError("No YouTube channel found for this account")

    channel = items[0]
    return {
        "channel_name": channel["snippet"]["title"],
        "channel_id": channel["id"],
    }
