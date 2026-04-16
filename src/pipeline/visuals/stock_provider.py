"""Pexels stock photo provider for the visuals pipeline.

Searches the Pexels API for photos matching each visual cue description,
downloads, caches, and resizes them to the configured resolution.  Falls
back to the PlaceholderProvider when a search returns no results or a
network error occurs — so the pipeline never fails on a single bad query.

Free tier: 200 requests / hour, 20 000 / month.  No attribution required.
https://www.pexels.com/api/documentation/
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

from src.pipeline.visuals.providers import (
    VisualRequest,
    VisualResult,
    VisualsProvider,
)

logger = logging.getLogger(__name__)

_PEXELS_SEARCH_URL = "https://api.pexels.com/v1/search"

# Words stripped when simplifying a cue description for a broader search.
_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "of",
        "in",
        "on",
        "at",
        "to",
        "for",
        "with",
        "and",
        "or",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "that",
        "this",
        "it",
        "its",
        "from",
        "by",
        "as",
        "into",
        "through",
        "about",
        "up",
        "out",
        "over",
        "showing",
        "depicting",
        "featuring",
        "dramatic",
        "close-up",
        "closeup",
        "wide",
        "shot",
        "angle",
        "view",
    }
)

_MAX_RETRIES = 3
_RETRY_BACKOFF_BASE = 1.0  # seconds


class PexelsStockProvider(VisualsProvider):
    """Fetches stock photos from the Pexels API."""

    @property
    def name(self) -> str:
        return "pexels"

    def is_available(self) -> bool:
        return bool(os.getenv("PEXELS_API_KEY"))

    def generate(self, request: VisualRequest) -> VisualResult:
        import httpx

        api_key = os.environ["PEXELS_API_KEY"]

        # 1. Search with full description
        photos = self._search(httpx, api_key, request.description, request)
        if not photos:
            # 2. Simplify and retry
            simplified = _simplify_query(request.description)
            if simplified and simplified != request.description:
                logger.info("Pexels: no results for %r, retrying with %r", request.description, simplified)
                photos = self._search(httpx, api_key, simplified, request)

        if not photos:
            # 3. Fall back to placeholder
            logger.warning(
                "Pexels: no results for visual %d (%r), falling back to placeholder",
                request.index,
                request.description,
            )
            return self._placeholder_fallback(request)

        photo = photos[0]
        photo_id = photo["id"]
        src_url = self._pick_size(photo["src"], request.config.resolution)

        # Download (with cache)
        cache_dir = request.output_path.parents[3] / ".stock_cache" / "pexels"
        cached = self._download(httpx, src_url, photo_id, cache_dir)

        # Resize + center-crop → PNG at exact resolution
        _resize_and_save(cached, request.output_path, request.config.resolution)

        logger.info(
            "Pexels: visual %d → photo %d (%s) → %s",
            request.index,
            photo_id,
            src_url,
            request.output_path,
        )
        return VisualResult(index=request.index, image_path=request.output_path)

    # --- Private helpers ---

    def _search(
        self,
        httpx_mod,
        api_key: str,
        query: str,
        request: VisualRequest,
    ) -> list[dict]:
        """Search Pexels for landscape photos matching *query*."""
        if not query.strip():
            return []

        orientation = "landscape"
        aspect = request.config.aspect_ratio
        if aspect and aspect.replace(" ", "") in ("9:16", "9x16"):
            orientation = "portrait"

        params = {
            "query": query,
            "per_page": 5,
            "orientation": orientation,
        }
        headers = {"Authorization": api_key}

        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                resp = httpx_mod.get(
                    _PEXELS_SEARCH_URL,
                    params=params,
                    headers=headers,
                    timeout=30.0,
                )
            except (httpx_mod.TimeoutException, httpx_mod.ConnectError) as exc:
                if attempt < _MAX_RETRIES:
                    delay = _RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                    logger.warning("Pexels: %s (attempt %d/%d), retrying in %.1fs", exc, attempt, _MAX_RETRIES, delay)
                    time.sleep(delay)
                    continue
                logger.error("Pexels: search failed after %d attempts: %s", _MAX_RETRIES, exc)
                return []

            if resp.status_code == 429:
                logger.warning("Pexels: rate-limited (429), skipping search")
                return []

            if resp.status_code >= 500:
                if attempt < _MAX_RETRIES:
                    delay = _RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                    logger.warning("Pexels: %d (attempt %d/%d), retrying in %.1fs", resp.status_code, attempt, _MAX_RETRIES, delay)
                    time.sleep(delay)
                    continue
                logger.error("Pexels: search failed with %d after %d attempts", resp.status_code, _MAX_RETRIES)
                return []

            if resp.status_code != 200:
                logger.error("Pexels: unexpected status %d: %s", resp.status_code, resp.text[:200])
                return []

            # Log rate-limit headroom
            remaining = resp.headers.get("X-Ratelimit-Remaining")
            if remaining and int(remaining) < 20:
                logger.warning("Pexels: only %s requests remaining this hour", remaining)

            data = resp.json()
            return data.get("photos", [])

        return []  # unreachable, but keeps mypy happy

    @staticmethod
    def _pick_size(src: dict, resolution: tuple[int, int]) -> str:
        """Choose the Pexels image size closest to (but not smaller than) the target width."""
        target_w = resolution[0]
        if target_w > 940:
            return src.get("large2x") or src.get("large") or src["original"]
        return src.get("large") or src.get("large2x") or src["original"]

    def _download(
        self,
        httpx_mod,
        url: str,
        photo_id: int,
        cache_dir: Path,
    ) -> Path:
        """Download a photo, using a file-based cache keyed by photo ID."""
        cache_dir.mkdir(parents=True, exist_ok=True)
        cached_path = cache_dir / f"{photo_id}.jpg"

        if cached_path.exists():
            logger.debug("Pexels: cache hit for photo %d", photo_id)
            return cached_path

        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                resp = httpx_mod.get(url, timeout=30.0, follow_redirects=True)
                resp.raise_for_status()
                cached_path.write_bytes(resp.content)
                return cached_path
            except (httpx_mod.TimeoutException, httpx_mod.ConnectError, httpx_mod.HTTPStatusError) as exc:
                if attempt < _MAX_RETRIES:
                    delay = _RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                    logger.warning("Pexels: download %s (attempt %d/%d), retrying in %.1fs", exc, attempt, _MAX_RETRIES, delay)
                    time.sleep(delay)
                    continue
                logger.error("Pexels: download failed after %d attempts: %s", _MAX_RETRIES, exc)
                raise

    @staticmethod
    def _placeholder_fallback(request: VisualRequest) -> VisualResult:
        from src.pipeline.visuals.placeholder_provider import PlaceholderProvider

        return PlaceholderProvider().generate(request)


def _simplify_query(description: str) -> str:
    """Strip stop words and visual-cue jargon, keeping up to 4 content words."""
    words = [w.strip(",.;:!?\"'()[]") for w in description.lower().split()]
    content = [w for w in words if w and w not in _STOP_WORDS]
    return " ".join(content[:4])


def _resize_and_save(
    source: Path,
    output: Path,
    resolution: tuple[int, int],
) -> None:
    """Resize and center-crop *source* to exact *resolution*, save as PNG."""
    from PIL import Image, ImageOps

    with Image.open(source) as img:
        img = img.convert("RGB")
        fitted = ImageOps.fit(img, resolution, method=Image.LANCZOS)
        output.parent.mkdir(parents=True, exist_ok=True)
        fitted.save(output, format="PNG")
