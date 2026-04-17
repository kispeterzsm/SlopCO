"""YouTube Data API v3 uploader provider.

Handles OAuth2 authentication via refresh token, resumable video upload,
and custom thumbnail upload. All credentials come from environment variables.
"""

from __future__ import annotations

import logging
import os

from src.pipeline.uploader.providers import (
    UploadRequest,
    UploadResult,
    UploaderProvider,
)

logger = logging.getLogger(__name__)

_TOKEN_URI = "https://oauth2.googleapis.com/token"
_YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"


class YouTubeAPIProvider(UploaderProvider):
    """Uploads videos to YouTube via the Data API v3."""

    @property
    def name(self) -> str:
        return "youtube-api"

    def is_available(self) -> bool:
        if not os.getenv("YOUTUBE_CLIENT_ID") or not os.getenv("YOUTUBE_CLIENT_SECRET"):
            return False
        # At least one refresh token must exist (default or per-channel)
        return bool(os.getenv("YOUTUBE_REFRESH_TOKEN") or any(
            v for k, v in os.environ.items() if k.startswith("YOUTUBE_REFRESH_TOKEN_")
        ))

    def upload(self, request: UploadRequest) -> UploadResult:
        """Upload video, set metadata, and optionally upload a custom thumbnail."""
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        youtube = build("youtube", "v3", credentials=self._build_credentials(
            request.config.youtube_refresh_token_env,
        ))

        body = {
            "snippet": {
                "title": request.title,
                "description": request.description,
                "tags": request.tags,
                "categoryId": request.category,
                "defaultLanguage": request.config.default_language,
            },
            "status": {
                "privacyStatus": request.privacy,
                "selfDeclaredMadeForKids": False,
            },
        }

        media = MediaFileUpload(
            str(request.video_path),
            chunksize=10 * 1024 * 1024,  # 10 MB chunks
            resumable=True,
        )

        logger.info(
            "Uploading video '%s' (%s) to YouTube...",
            request.title,
            request.video_path,
        )

        insert_request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        response = self._execute_resumable_upload(insert_request)
        video_id = response["id"]

        logger.info("Video uploaded successfully: https://youtu.be/%s", video_id)

        # Upload custom thumbnail if available (non-fatal — video is already up)
        if request.thumbnail_path and request.thumbnail_path.exists():
            try:
                self._upload_thumbnail(youtube, video_id, request.thumbnail_path)
            except Exception as e:
                logger.warning(
                    "Custom thumbnail upload failed (video still uploaded): %s. "
                    "New channels need phone verification for custom thumbnails — "
                    "go to youtube.com/verify",
                    e,
                )

        return UploadResult(
            youtube_id=video_id,
            youtube_url=f"https://youtu.be/{video_id}",
        )

    def _build_credentials(self, refresh_token_env: str = "YOUTUBE_REFRESH_TOKEN"):
        """Build OAuth2 credentials from environment variables.

        Uses the per-channel refresh token env var name, falling back to
        the default YOUTUBE_REFRESH_TOKEN if the per-channel var is not set.
        """
        from google.oauth2.credentials import Credentials

        refresh_token = os.getenv(refresh_token_env) or os.getenv("YOUTUBE_REFRESH_TOKEN")
        if not refresh_token:
            raise RuntimeError(
                f"No YouTube refresh token found. Set {refresh_token_env} "
                f"(or YOUTUBE_REFRESH_TOKEN) in .env. "
                f"Run 'python scripts/youtube_auth.py' to obtain one."
            )

        return Credentials(
            token=None,
            refresh_token=refresh_token,
            client_id=os.environ["YOUTUBE_CLIENT_ID"],
            client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
            token_uri=_TOKEN_URI,
        )

    def _execute_resumable_upload(self, request) -> dict:
        """Execute a resumable upload, logging progress."""
        from googleapiclient.errors import HttpError

        response = None
        while response is None:
            try:
                status, response = request.next_chunk()
            except HttpError as e:
                if e.resp.status == 403:
                    raise RuntimeError(
                        "YouTube API quota exceeded. Daily limit is 10,000 units "
                        "(1,600 per upload, ~6 uploads/day). Try again tomorrow."
                    ) from e
                raise

            if status:
                pct = int(status.progress() * 100)
                logger.info("Upload progress: %d%%", pct)

        return response

    def _upload_thumbnail(self, youtube, video_id: str, thumbnail_path) -> None:
        """Upload a custom thumbnail for the video."""
        from googleapiclient.http import MediaFileUpload

        logger.info("Uploading custom thumbnail for video %s", video_id)
        media = MediaFileUpload(str(thumbnail_path), mimetype="image/png")
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=media,
        ).execute()
        logger.info("Thumbnail uploaded successfully")
