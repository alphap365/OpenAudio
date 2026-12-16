"""Persistent archive of downloaded tracks inspired by spotDL's --archive."""

from __future__ import annotations

import logging
from pathlib import Path
import threading
from typing import Dict, Optional, Set, Tuple

from openaudio.core.models import TrackMetadata

logger = logging.getLogger(__name__)

_LOCK = threading.RLock()
# path -> (stat signature, entries)
_CACHE: Dict[Path, Tuple[Optional[Tuple[int, int]], Set[str]]] = {}


def archive_key(track: TrackMetadata) -> str:
    """Return a stable key used to recognise an already-downloaded track."""
    provider = (track.source_provider or "").strip().casefold()
    source_id = (track.source_id or "").strip()
    if provider and provider != "unknown" and source_id:
        return f"{provider}:{source_id}"
    if track.youtube_id:
        return f"youtube:{track.youtube_id}"
    if track.isrc:
        return f"isrc:{track.isrc.strip().upper()}"
    if track.source_url:
        return f"url:{track.source_url.strip()}"
    title = " ".join((track.title or "").casefold().split())
    if title:
        artist = " ".join((track.artist_str or "").casefold().split())
        return f"track:{artist}:{title}"
    return ""


class DownloadArchive:
    """Thread-safe ``.txt`` archive of downloaded track keys."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path).expanduser()

    def _resolve_path(self) -> Path:
        return self.path.resolve()

    def contains(self, track: TrackMetadata) -> bool:
        key = archive_key(track)
        if not key:
            return False
        return key in self._load()

    def add(self, track: TrackMetadata) -> bool:
        key = archive_key(track)
        if not key:
            return False
        with _LOCK:
            entries = self._load_locked()
            if key in entries:
                return False
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as archive_file:
                    archive_file.write(f"{key}\n")
            except OSError as exc:
                logger.warning("Could not update download archive %s: %s", self.path, exc)
                return False
            entries.add(key)
            try:
                stat = self.path.stat()
                signature: Optional[Tuple[int, int]] = (stat.st_size, stat.st_mtime_ns)
            except OSError:
                signature = None
            _CACHE[self._resolve_path()] = (signature, entries)
        return True

    def _stat_signature(self) -> Optional[Tuple[int, int]]:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return (stat.st_size, stat.st_mtime_ns)

    def _load(self) -> Set[str]:
        with _LOCK:
            return self._load_locked()

    def _load_locked(self) -> Set[str]:
        resolved = self._resolve_path()
        signature = self._stat_signature()
        cached = _CACHE.get(resolved)
        if cached is not None and cached[0] == signature:
            return cached[1]
        entries: Set[str] = set()
        if signature is not None:
            try:
                with open(self.path, "r", encoding="utf-8") as archive_file:
                    entries = {
                        line.strip()
                        for line in archive_file
                        if line.strip() and not line.lstrip().startswith("#")
                    }
            except OSError as exc:
                logger.warning("Could not read download archive %s: %s", self.path, exc)
        _CACHE[resolved] = (signature, entries)
        return entries


def clear_archive_cache() -> None:
    """Clear the in-memory archive cache (primarily for tests)."""
    with _LOCK:
        _CACHE.clear()
