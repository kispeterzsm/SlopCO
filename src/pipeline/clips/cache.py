"""On-disk clip cache, keyed by sha1(source_url).

Reruns of the same channel topic should not re-download clips. We persist
each downloaded mp4 plus a sidecar JSON containing the ClipAsset metadata,
so we don't have to re-probe with ffprobe on cache hits.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from src.pipeline.clips.providers import ClipAsset


def url_hash(url: str) -> str:
    """Stable sha1 hex digest of a URL — used as the cache filename stem."""
    return hashlib.sha1(url.encode("utf-8")).hexdigest()


def cache_path(cache_dir: Path, url: str, ext: str = "mp4") -> Path:
    """Return the cache file path for a URL. Caller mkdirs cache_dir."""
    return cache_dir / f"{url_hash(url)}.{ext}"


def sidecar_path(asset_path: Path) -> Path:
    """Path to the JSON sidecar for a cached clip."""
    return asset_path.with_suffix(asset_path.suffix + ".json")


def write_sidecar(asset: ClipAsset) -> None:
    """Persist the ClipAsset payload as a JSON sidecar."""
    data = asdict(asset)
    data["path"] = str(asset.path)
    sidecar_path(asset.path).write_text(json.dumps(data, indent=2), encoding="utf-8")


def read_sidecar(asset_path: Path) -> ClipAsset | None:
    """Load a cached ClipAsset from its sidecar; None if missing/invalid."""
    side = sidecar_path(asset_path)
    if not side.exists():
        return None
    try:
        data = json.loads(side.read_text(encoding="utf-8"))
        return ClipAsset(
            path=Path(data["path"]),
            duration_s=float(data["duration_s"]),
            source_url=data["source_url"],
            source_title=data["source_title"],
            creator=data["creator"],
            platform=data["platform"],
            license=data.get("license"),
            attribution_required=bool(data.get("attribution_required", True)),
            width=int(data.get("width", 0)),
            height=int(data.get("height", 0)),
            has_audio=bool(data.get("has_audio", True)),
        )
    except (KeyError, ValueError, json.JSONDecodeError):
        return None
