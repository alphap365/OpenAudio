"""Persistent local music library repository and app-managed playlists."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from openaudio.domain.models import PlaylistInfo, TrackMetadata
from openaudio.library import schema
from openaudio.library.migrations import MigrationResult, migrate_to_v2
from openaudio.library.scanner import _read_local_metadata
from openaudio.library.schema import (
    AUDIO_EXTENSIONS,
    DATABASE_FILENAME,
    LATEST_SCHEMA_VERSION,
    SCHEMA_VERSION,
    LibraryError,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LibraryItem:
    id: int
    metadata: TrackMetadata
    path: Path | None = None
    favorite: bool = False
    missing: bool = False


@dataclass(frozen=True)
class PlaylistRecord:
    id: int
    name: str
    source_url: str
    source_type: str
    track_count: int


@dataclass(frozen=True)
class ArtistRecord:
    name: str
    track_count: int
    album_count: int


@dataclass(frozen=True)
class ScanFailure:
    path: Path
    error: str


@dataclass(frozen=True)
class ScanResult:
    indexed: int
    unchanged: int
    failures: tuple[ScanFailure, ...]


@dataclass(frozen=True)
class MetadataRepairResult:
    metadata: TrackMetadata
    fields: tuple[str, ...]
    applied: bool


class _ArtistAggregate(TypedDict):
    name: str
    tracks: int
    albums: set[str]


class MusicLibrary:
    """One SQLite database for every local and online item in an output folder."""

    SCHEMA_VERSION = schema.SCHEMA_VERSION
    LATEST_SCHEMA_VERSION = schema.LATEST_SCHEMA_VERSION

    def __init__(self, output_dir: Path | str, database_path: Path | str | None = None):
        self.root = Path(output_dir).expanduser().resolve()
        self.database_path = (
            Path(database_path).expanduser().resolve()
            if database_path is not None
            else self.root / DATABASE_FILENAME
        )
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection, None, None]:
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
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
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if version > self.LATEST_SCHEMA_VERSION:
                raise LibraryError(
                    f"Library database version {version} is newer than supported "
                    f"version {self.LATEST_SCHEMA_VERSION}"
                )
            connection.execute("PRAGMA journal_mode = WAL")
            schema.create_base_schema(connection)
            if version == 0:
                connection.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")

    def schema_version(self) -> int:
        with self._connection() as connection:
            return int(connection.execute("PRAGMA user_version").fetchone()[0])

    def migrate(
        self,
        *,
        backup: bool = True,
        backup_destination: Path | str | None = None,
        dry_run: bool = False,
    ) -> MigrationResult:
        """Opt in to migrating this library database to schema v2 (FTS5)."""

        return migrate_to_v2(
            self.database_path,
            backup=backup,
            backup_destination=backup_destination,
            dry_run=dry_run,
        )

    def _stored_path(self, path: Path | str) -> str:
        resolved = Path(path).expanduser().resolve()
        try:
            return resolved.relative_to(self.root).as_posix()
        except ValueError:
            return str(resolved)

    def _absolute_path(self, stored: str | None) -> Path | None:
        if not stored:
            return None
        path = Path(stored)
        return path if path.is_absolute() else self.root / path

    @staticmethod
    def _source_key(metadata: TrackMetadata) -> str | None:
        provider = (metadata.source_provider or "unknown").strip().casefold()
        identity = metadata.source_id or metadata.source_url
        if not identity:
            return None
        return f"{provider}:{identity.strip()}"

    @staticmethod
    def _metadata_values(metadata: TrackMetadata) -> tuple:
        return (
            metadata.source_url or "",
            metadata.source_id or "",
            metadata.source_provider or "unknown",
            metadata.title,
            json.dumps(metadata.artists, ensure_ascii=False),
            metadata.album or "",
            metadata.album_artist or "",
            max(0.0, float(metadata.duration_seconds or 0)),
            max(1, int(metadata.track_number or 1)),
            max(1, int(metadata.total_tracks or 1)),
            max(1, int(metadata.disc_number or 1)),
            metadata.release_year,
            metadata.isrc,
            metadata.genre,
            metadata.cover_url,
        )

    def _upsert(
        self,
        connection: sqlite3.Connection,
        metadata: TrackMetadata,
        path: Path | str | None = None,
        file_size: int | None = None,
        modified_ns: int | None = None,
    ) -> int:
        stored_path = self._stored_path(path) if path is not None else None
        source_key = self._source_key(metadata)
        existing = None
        if stored_path is not None:
            existing = connection.execute(
                "SELECT id, favorite FROM tracks WHERE path = ?",
                (stored_path,),
            ).fetchone()
        if existing is None and source_key is not None:
            existing = connection.execute(
                "SELECT id, favorite FROM tracks WHERE source_key = ?",
                (source_key,),
            ).fetchone()

        values = self._metadata_values(metadata)
        if existing:
            connection.execute(
                """
                UPDATE tracks SET source_key=COALESCE(?, source_key),
                    path=COALESCE(?, path), source_url=?, source_id=?, source_provider=?,
                    title=?, artists_json=?, album=?, album_artist=?,
                    duration_seconds=?, track_number=?, total_tracks=?,
                    disc_number=?, release_year=?, isrc=?, genre=?, cover_url=?,
                    file_size=?, modified_ns=?, missing=0, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
                """,
                (
                    source_key,
                    stored_path,
                    *values,
                    file_size,
                    modified_ns,
                    existing["id"],
                ),
            )
            return int(existing["id"])

        cursor = connection.execute(
            """
            INSERT INTO tracks (
                source_key, path, source_url, source_id, source_provider, title,
                artists_json, album, album_artist, duration_seconds, track_number,
                total_tracks, disc_number, release_year, isrc, genre, cover_url,
                file_size, modified_ns, missing
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (source_key, stored_path, *values, file_size, modified_ns),
        )
        if cursor.lastrowid is None:
            raise LibraryError("Could not retrieve the saved track ID")
        return cursor.lastrowid

    def add_track(self, metadata: TrackMetadata, path: Path | str | None = None) -> int:
        file_size = modified_ns = None
        if path is not None:
            stat = Path(path).expanduser().stat()
            file_size, modified_ns = stat.st_size, stat.st_mtime_ns
        with self._connection() as connection:
            return self._upsert(connection, metadata, path, file_size, modified_ns)

    @staticmethod
    def _item(row: sqlite3.Row, root: Path) -> LibraryItem:
        artists = json.loads(row["artists_json"])
        metadata = TrackMetadata(
            title=row["title"],
            artists=artists,
            album=row["album"],
            album_artist=row["album_artist"],
            duration_seconds=row["duration_seconds"],
            track_number=row["track_number"],
            total_tracks=row["total_tracks"],
            disc_number=row["disc_number"],
            release_year=row["release_year"],
            isrc=row["isrc"],
            genre=row["genre"],
            cover_url=row["cover_url"],
            source_url=row["source_url"] or None,
            source_id=row["source_id"] or None,
            source_provider=row["source_provider"],
        )
        stored = row["path"]
        path = None
        if stored:
            candidate = Path(stored)
            path = candidate if candidate.is_absolute() else root / candidate
        return LibraryItem(
            id=row["id"],
            metadata=metadata,
            path=path,
            favorite=bool(row["favorite"]),
            missing=bool(row["missing"]),
        )

    @staticmethod
    def _use_fts(connection: sqlite3.Connection, query_text: str) -> str | None:
        """Return a usable FTS query or ``None`` to use substring search."""

        if not schema.has_fts_table(connection):
            return None
        fts_query = schema.build_fts_query(query_text)
        if not fts_query:
            return None
        try:
            probe = connection.execute(
                f"SELECT 1 FROM {schema.FTS_TABLE} "
                f"WHERE {schema.FTS_TABLE} MATCH ? LIMIT 1",
                (fts_query,),
            ).fetchone()
        except sqlite3.OperationalError:
            return None
        # Token-prefix FTS does not match mid-token substrings; fall back to
        # the legacy scan when the index has no candidates at all.
        if probe is None:
            return None
        return fts_query

    def list_tracks(
        self,
        query: str = "",
        *,
        favorites_only: bool = False,
        include_missing: bool = False,
        limit: int | None = 500,
        offset: int = 0,
    ) -> list[LibraryItem]:
        clauses = []
        values: list[object] = []
        if not include_missing:
            clauses.append("missing = 0")
        if favorites_only:
            clauses.append("favorite = 1")
        query_text = query.strip()
        with self._connection() as connection:
            if query_text:
                fts_query = self._use_fts(connection, query_text)
                if fts_query is not None:
                    clauses.append(
                        "id IN (SELECT rowid FROM "
                        f"{schema.FTS_TABLE} WHERE {schema.FTS_TABLE} MATCH ?)"
                    )
                    values.append(fts_query)
                else:
                    clauses.append(
                        "instr(lower(title || ' ' || artists_json || ' ' || album), "
                        "lower(?)) > 0"
                    )
                    values.append(query_text)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            pagination = ""
            if limit is not None:
                pagination = "LIMIT ? OFFSET ?"
                values.extend([max(1, min(int(limit), 5000)), max(0, int(offset))])
            rows = connection.execute(
                f"SELECT * FROM tracks {where} ORDER BY title COLLATE NOCASE, id "
                f"{pagination}",
                tuple(values),
            ).fetchall()
        return [self._item(row, self.root) for row in rows]

    def list_artists(self) -> list[ArtistRecord]:
        """Aggregate local and online tracks by credited artist name."""

        with self._connection() as connection:
            rows = connection.execute(
                "SELECT artists_json, album, album_artist FROM tracks WHERE missing = 0"
            ).fetchall()
        artists: dict[str, _ArtistAggregate] = {}
        for row in rows:
            try:
                names = [
                    str(name).strip()
                    for name in json.loads(row["artists_json"])
                    if str(name).strip()
                ]
            except (TypeError, ValueError):
                names = []
            if not names:
                fallback = str(row["album_artist"] or "").strip()
                names = [fallback] if fallback else ["Unknown Artist"]
            album = str(row["album"] or "").strip()
            seen_for_track: set[str] = set()
            for name in names:
                key = name.casefold()
                if key in seen_for_track:
                    continue
                seen_for_track.add(key)
                record = artists.setdefault(
                    key,
                    {"name": name, "tracks": 0, "albums": set()},
                )
                record["tracks"] += 1
                if album:
                    record["albums"].add(album.casefold())
        result = [
            ArtistRecord(
                name=record["name"],
                track_count=record["tracks"],
                album_count=len(record["albums"]),
            )
            for record in artists.values()
        ]
        result.sort(key=lambda artist: artist.name.casefold())
        return result

    def tracks_for_artist(self, artist_name: str) -> list[LibraryItem]:
        target = artist_name.strip().casefold()
        if not target:
            return []
        matches = []
        for item in self.list_tracks(limit=None):
            metadata = item.metadata
            names = [
                name.strip().casefold() for name in metadata.artists if name.strip()
            ]
            if not names and metadata.album_artist:
                names = [metadata.album_artist.strip().casefold()]
            if target in names:
                matches.append(item)
        return matches

    def get_track(self, track_id: int) -> LibraryItem | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM tracks WHERE id = ?", (int(track_id),)
            ).fetchone()
        return self._item(row, self.root) if row else None

    def find_track_by_path(self, path: Path | str) -> LibraryItem | None:
        stored_path = self._stored_path(path)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM tracks WHERE path = ?", (stored_path,)
            ).fetchone()
        return self._item(row, self.root) if row else None

    def track_count(self, *, include_missing: bool = False) -> int:
        query = "SELECT COUNT(*) FROM tracks"
        if not include_missing:
            query += " WHERE missing = 0"
        with self._connection() as connection:
            return int(connection.execute(query).fetchone()[0])

    def set_favorite(self, track_id: int, favorite: bool) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE tracks SET favorite=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (int(favorite), int(track_id)),
            )
            if cursor.rowcount == 0:
                raise LibraryError(f"Track {track_id} is not in this library")

    def delete_track(self, track_id: int) -> None:
        """Remove a library record only; audio files are never deleted here."""
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM tracks WHERE id = ?", (int(track_id),)
            )
            if cursor.rowcount == 0:
                raise LibraryError(f"Track {track_id} is not in this library")

    def scan(self) -> ScanResult:
        if not self.root.is_dir():
            raise LibraryError(f"Music folder does not exist: {self.root}")

        indexed = unchanged = 0
        failures: list[ScanFailure] = []
        seen: set[str] = set()
        with self._connection() as connection:
            for row in connection.execute(
                "SELECT id, path FROM tracks WHERE path IS NOT NULL"
            ):
                stored = Path(row["path"])
                if stored.is_absolute():
                    # External files are not visited by the walk below, so
                    # refresh their existence state here.
                    connection.execute(
                        "UPDATE tracks SET missing=? WHERE id=?",
                        (0 if stored.is_file() else 1, row["id"]),
                    )
                else:
                    connection.execute(
                        "UPDATE tracks SET missing=1 WHERE id=?", (row["id"],)
                    )
            for directory, subdirs, filenames in os.walk(self.root, followlinks=False):
                subdirs[:] = sorted(
                    name
                    for name in subdirs
                    if not (Path(directory) / name).is_symlink()
                )
                for filename in sorted(filenames):
                    path = Path(directory) / filename
                    if path.suffix.casefold() not in AUDIO_EXTENSIONS:
                        continue
                    stored_path = self._stored_path(path)
                    seen.add(stored_path)
                    try:
                        stat = path.stat()
                        previous = connection.execute(
                            "SELECT file_size, modified_ns FROM tracks WHERE path=?",
                            (stored_path,),
                        ).fetchone()
                        if (
                            previous
                            and previous["file_size"] == stat.st_size
                            and previous["modified_ns"] == stat.st_mtime_ns
                        ):
                            connection.execute(
                                "UPDATE tracks SET missing=0 WHERE path=?",
                                (stored_path,),
                            )
                            unchanged += 1
                            continue
                        metadata, file_size, modified_ns = _read_local_metadata(path)
                        self._upsert(
                            connection,
                            metadata,
                            path,
                            file_size,
                            modified_ns,
                        )
                        indexed += 1
                    except (OSError, LibraryError, ValueError) as exc:
                        failures.append(ScanFailure(path, str(exc)))
                        logger.warning("Could not index music file %s: %s", path, exc)
            for stored_path in seen:
                connection.execute(
                    "UPDATE tracks SET missing=0 WHERE path=?", (stored_path,)
                )
        return ScanResult(indexed, unchanged, tuple(failures))

    def repair_metadata(
        self, path: Path | str, *, apply_to_file: bool = True
    ) -> MetadataRepairResult:
        from openaudio.core.enrichment import MetadataEnricher
        from openaudio.download.tagger import AudioTagger

        audio_path = Path(path).expanduser().resolve()
        metadata, _, _ = _read_local_metadata(audio_path)
        before = {
            "title": metadata.title,
            "artists": tuple(metadata.artists),
            "album": metadata.album,
            "album_artist": metadata.album_artist,
            "release_year": metadata.release_year,
            "isrc": metadata.isrc,
            "genre": metadata.genre,
            "cover_url": metadata.cover_url,
            "duration_seconds": metadata.duration_seconds,
        }
        MetadataEnricher.enrich(metadata, enabled=True, deep=True)
        fields = tuple(
            name
            for name, old_value in before.items()
            if old_value
            != (
                tuple(metadata.artists)
                if name == "artists"
                else getattr(metadata, name)
            )
        )
        tag_fields = (
            AudioTagger.fill_missing_metadata(audio_path, metadata)
            if fields and apply_to_file
            else []
        )
        if fields:
            self.add_track(metadata, audio_path)
        return MetadataRepairResult(metadata, fields, bool(tag_fields))

    def create_playlist(
        self,
        name: str,
        *,
        source_url: str = "",
        source_type: str = "local",
        author: str = "",
        cover_url: str | None = None,
    ) -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Playlist name cannot be empty")
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO playlists(name, source_url, source_type, author, cover_url)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET source_url=excluded.source_url,
                    source_type=excluded.source_type, author=excluded.author,
                    cover_url=excluded.cover_url, updated_at=CURRENT_TIMESTAMP
                """,
                (clean_name, source_url, source_type, author, cover_url),
            )
            row = connection.execute(
                "SELECT id FROM playlists WHERE name = ? COLLATE NOCASE",
                (clean_name,),
            ).fetchone()
            return int(row["id"])

    def rename_playlist(self, playlist_id: int, new_name: str) -> None:
        clean_name = new_name.strip()
        if not clean_name:
            raise ValueError("Playlist name cannot be empty")
        with self._connection() as connection:
            playlist = connection.execute(
                "SELECT id FROM playlists WHERE id=?", (int(playlist_id),)
            ).fetchone()
            if playlist is None:
                raise LibraryError(f"Playlist {playlist_id} is not in this library")
            conflict = connection.execute(
                "SELECT id FROM playlists WHERE name = ? COLLATE NOCASE AND id != ?",
                (clean_name, int(playlist_id)),
            ).fetchone()
            if conflict is not None:
                raise LibraryError(f"A playlist named '{clean_name}' already exists")
            connection.execute(
                "UPDATE playlists SET name=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (clean_name, int(playlist_id)),
            )

    def delete_playlist(self, playlist_id: int) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM playlists WHERE id=?", (int(playlist_id),)
            )
            if cursor.rowcount == 0:
                raise LibraryError(f"Playlist {playlist_id} is not in this library")

    def add_to_playlist(self, playlist_id: int, track_id: int) -> bool:
        with self._connection() as connection:
            playlist = connection.execute(
                "SELECT id FROM playlists WHERE id=?", (int(playlist_id),)
            ).fetchone()
            track = connection.execute(
                "SELECT id FROM tracks WHERE id=?", (int(track_id),)
            ).fetchone()
            if playlist is None:
                raise LibraryError(f"Playlist {playlist_id} is not in this library")
            if track is None:
                raise LibraryError(f"Track {track_id} is not in this library")
            position = connection.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM playlist_tracks "
                "WHERE playlist_id=?",
                (int(playlist_id),),
            ).fetchone()[0]
            cursor = connection.execute(
                "INSERT OR IGNORE INTO playlist_tracks(playlist_id, track_id, position) "
                "VALUES (?, ?, ?)",
                (int(playlist_id), int(track_id), int(position)),
            )
            return cursor.rowcount > 0

    def remove_from_playlist(self, playlist_id: int, track_id: int) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT position FROM playlist_tracks WHERE playlist_id=? AND track_id=?",
                (int(playlist_id), int(track_id)),
            ).fetchone()
            if row is None:
                return False
            position = int(row["position"])
            cursor = connection.execute(
                "DELETE FROM playlist_tracks WHERE playlist_id=? AND track_id=?",
                (int(playlist_id), int(track_id)),
            )
            connection.execute(
                "UPDATE playlist_tracks SET position=position-1 "
                "WHERE playlist_id=? AND position > ?",
                (int(playlist_id), position),
            )
            return cursor.rowcount > 0

    def save_online_playlist(self, playlist: PlaylistInfo) -> int:
        playlist_id = self.create_playlist(
            playlist.title,
            source_url=playlist.source_url,
            source_type=playlist.source_type,
            author=playlist.author,
            cover_url=playlist.cover_url,
        )
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM playlist_tracks WHERE playlist_id=?", (playlist_id,)
            )
            for position, metadata in enumerate(playlist.tracks, 1):
                track_id = self._upsert(connection, metadata)
                connection.execute(
                    "INSERT INTO playlist_tracks(playlist_id, track_id, position) "
                    "VALUES (?, ?, ?)",
                    (playlist_id, track_id, position),
                )
        return playlist_id

    def list_playlists(self) -> list[PlaylistRecord]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT p.id, p.name, p.source_url, p.source_type,
                    COUNT(pt.track_id) AS count
                FROM playlists p LEFT JOIN playlist_tracks pt ON pt.playlist_id=p.id
                GROUP BY p.id ORDER BY p.name COLLATE NOCASE
                """
            ).fetchall()
        return [
            PlaylistRecord(
                id=row["id"],
                name=row["name"],
                source_url=row["source_url"],
                source_type=row["source_type"],
                track_count=row["count"],
            )
            for row in rows
        ]

    def playlist_tracks(self, playlist_id: int) -> list[LibraryItem]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT t.* FROM tracks t
                JOIN playlist_tracks pt ON pt.track_id=t.id
                WHERE pt.playlist_id=? ORDER BY pt.position
                """,
                (int(playlist_id),),
            ).fetchall()
        return [self._item(row, self.root) for row in rows]


__all__ = [
    "AUDIO_EXTENSIONS",
    "DATABASE_FILENAME",
    "LATEST_SCHEMA_VERSION",
    "SCHEMA_VERSION",
    "ArtistRecord",
    "LibraryError",
    "LibraryItem",
    "MetadataRepairResult",
    "MusicLibrary",
    "PlaylistRecord",
    "ScanFailure",
    "ScanResult",
]
