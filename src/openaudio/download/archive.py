"""Persistent archive of downloaded tracks inspired by spotDL's --archive."""

from __future__ import annotations

import logging
import shutil
import sqlite3
import threading
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from openaudio.domain.models import TrackMetadata

logger = logging.getLogger(__name__)

_LOCK = threading.RLock()
# path -> (stat signature, entries)
_CACHE: dict[Path, tuple[tuple[int, int] | None, set[str]]] = {}

SQLITE_ARCHIVE_SUFFIXES = frozenset({".sqlite", ".sqlite3", ".db"})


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
                with self.path.open("a", encoding="utf-8") as archive_file:
                    archive_file.write(f"{key}\n")
            except OSError as exc:
                logger.warning(
                    "Could not update download archive %s: %s", self.path, exc
                )
                return False
            entries.add(key)
            try:
                stat = self.path.stat()
                signature: tuple[int, int] | None = (stat.st_size, stat.st_mtime_ns)
            except OSError:
                signature = None
            _CACHE[self._resolve_path()] = (signature, entries)
        return True

    def _stat_signature(self) -> tuple[int, int] | None:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return (stat.st_size, stat.st_mtime_ns)

    def _load(self) -> set[str]:
        with _LOCK:
            return self._load_locked()

    def _load_locked(self) -> set[str]:
        resolved = self._resolve_path()
        signature = self._stat_signature()
        cached = _CACHE.get(resolved)
        if cached is not None and cached[0] == signature:
            return cached[1]
        entries: set[str] = set()
        if signature is not None:
            try:
                with self.path.open(encoding="utf-8") as archive_file:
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


def _read_text_archive_keys(path: Path) -> set[str]:
    keys: set[str] = set()
    try:
        with path.open(encoding="utf-8") as archive_file:
            keys = {
                line.strip()
                for line in archive_file
                if line.strip() and not line.lstrip().startswith("#")
            }
    except OSError as exc:
        logger.warning("Could not read download archive %s: %s", path, exc)
    return keys


class SqliteDownloadArchive:
    """Opt-in SQLite-backed archive; legacy ``.txt`` archives stay canonical."""

    SCHEMA_VERSION = 1

    def __init__(
        self,
        path: Path | str,
        *,
        legacy_text_path: Path | str | None = None,
    ) -> None:
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
        if legacy_text_path is not None:
            self.import_text(legacy_text_path)

    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=30)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS archive_entries (
                    key TEXT PRIMARY KEY,
                    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) WITHOUT ROWID
                """
            )
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if version > self.SCHEMA_VERSION:
                raise RuntimeError(
                    f"Archive database version {version} is newer than "
                    f"supported version {self.SCHEMA_VERSION}"
                )
            if version == 0:
                connection.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")

    def contains(self, track: TrackMetadata) -> bool:
        key = archive_key(track)
        if not key:
            return False
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM archive_entries WHERE key = ?", (key,)
            ).fetchone()
        return row is not None

    def add(self, track: TrackMetadata) -> bool:
        key = archive_key(track)
        if not key:
            return False
        with self._connection() as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO archive_entries(key) VALUES (?)", (key,)
            )
            return cursor.rowcount > 0

    def remove(self, track: TrackMetadata) -> bool:
        key = archive_key(track)
        if not key:
            return False
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM archive_entries WHERE key = ?", (key,)
            )
            return cursor.rowcount > 0

    def list_keys(self) -> list[str]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT key FROM archive_entries ORDER BY key"
            ).fetchall()
        return [str(row[0]) for row in rows]

    def __len__(self) -> int:
        with self._connection() as connection:
            return int(
                connection.execute("SELECT COUNT(*) FROM archive_entries").fetchone()[0]
            )

    def import_text(self, text_path: Path | str) -> int:
        """Import keys from a legacy text archive; existing keys are kept."""

        source = Path(text_path).expanduser()
        if not source.is_file():
            raise FileNotFoundError(f"Text archive not found: {source}")
        entries = _read_text_archive_keys(source)
        if not entries:
            return 0
        added = 0
        with self._connection() as connection:
            for key in sorted(entries):
                cursor = connection.execute(
                    "INSERT OR IGNORE INTO archive_entries(key) VALUES (?)",
                    (key,),
                )
                added += int(cursor.rowcount > 0)
        return added


def open_archive(path: Path | str) -> DownloadArchive | SqliteDownloadArchive:
    """Open an archive store by path suffix.

    ``.sqlite``, ``.sqlite3``, and ``.db`` opt in to SQLite; every other path
    (including the default ``.txt`` files) uses the legacy text archive.
    """

    archive_path = Path(path).expanduser()
    if archive_path.suffix.casefold() in SQLITE_ARCHIVE_SUFFIXES:
        return SqliteDownloadArchive(archive_path)
    return DownloadArchive(archive_path)


def migrate_text_archive_to_sqlite(
    text_archive: Path | str,
    sqlite_archive: Path | str | None = None,
    *,
    create_backup: bool = True,
) -> Path:
    """Import a legacy text archive into a new opt-in SQLite archive."""

    source = Path(text_archive).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Text archive not found: {source}")
    destination = (
        Path(sqlite_archive).expanduser()
        if sqlite_archive is not None
        else source.with_suffix(".sqlite3")
    )
    SqliteDownloadArchive(destination).import_text(source)
    if create_backup:
        try:
            shutil.copy2(source, source.with_name(source.name + ".bak"))
        except OSError:
            pass
    return destination


__all__ = [
    "SQLITE_ARCHIVE_SUFFIXES",
    "DownloadArchive",
    "SqliteDownloadArchive",
    "archive_key",
    "clear_archive_cache",
    "migrate_text_archive_to_sqlite",
    "open_archive",
]
