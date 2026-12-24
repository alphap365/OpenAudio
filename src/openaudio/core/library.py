"""Persistent local music library and app-managed playlists."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import sqlite3
from typing import Generator, Optional, TypedDict

from mutagen import File as MutagenFile

from openaudio.core.models import PlaylistInfo, TrackMetadata
from openaudio.domain.errors import LibraryError as DomainLibraryError

logger = logging.getLogger(__name__)

AUDIO_EXTENSIONS = frozenset(
    {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".opus", ".wav"}
)
DATABASE_FILENAME = ".openaudio-library.sqlite3"


class LibraryError(DomainLibraryError):
    """Raised when a library operation cannot be completed."""


@dataclass(frozen=True)
class LibraryItem:
    id: int
    metadata: TrackMetadata
    path: Optional[Path] = None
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


def _tag_text(tags: object, *keys: str) -> str:
    get = getattr(tags, "get", None)
    if not callable(get):
        return ""
    for key in keys:
        value = get(key)
        if isinstance(value, (list, tuple)):
            value = value[0] if value else ""
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _read_local_metadata(path: Path) -> tuple[TrackMetadata, int, int]:
    try:
        audio = MutagenFile(path, easy=True)
    except Exception as exc:
        raise LibraryError(f"Could not read audio metadata: {exc}") from exc
    if audio is None:
        raise LibraryError("Unsupported or invalid audio file")

    tags = audio.tags
    title = _tag_text(tags, "title") or path.stem
    artist_text = _tag_text(tags, "artist", "artists", "performer")
    artists = [part.strip() for part in artist_text.split(";") if part.strip()]
    if not artists and artist_text:
        artists = [artist_text]
    track_number = _tag_text(tags, "tracknumber")
    disc_number = _tag_text(tags, "discnumber")
    track_parts = track_number.split("/", 1)
    disc_parts = disc_number.split("/", 1)
    try:
        duration = float(audio.info.length) if audio.info else 0.0
    except (AttributeError, TypeError, ValueError):
        duration = 0.0

    metadata = TrackMetadata(
        title=title,
        artists=artists,
        album=_tag_text(tags, "album") or "Unknown Album",
        album_artist=_tag_text(tags, "albumartist") or (artists[0] if artists else ""),
        duration_seconds=duration,
        track_number=int(track_parts[0]) if track_parts[0].isdigit() else 1,
        total_tracks=(
            int(track_parts[1]) if len(track_parts) == 2 and track_parts[1].isdigit() else 1
        ),
        disc_number=int(disc_parts[0]) if disc_parts[0].isdigit() else 1,
        release_year=_tag_text(tags, "date", "originaldate")[:4] or None,
        isrc=_tag_text(tags, "isrc") or None,
        genre=_tag_text(tags, "genre") or None,
        source_provider="local",
    )
    stat = path.stat()
    return metadata, stat.st_size, stat.st_mtime_ns


class MusicLibrary:
    """One SQLite database for every local and online item in an output folder."""

    SCHEMA_VERSION = 1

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
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS tracks (
                    id INTEGER PRIMARY KEY,
                    source_key TEXT UNIQUE,
                    path TEXT UNIQUE,
                    source_url TEXT NOT NULL DEFAULT '',
                    source_id TEXT NOT NULL DEFAULT '',
                    source_provider TEXT NOT NULL DEFAULT 'unknown',
                    title TEXT NOT NULL,
                    artists_json TEXT NOT NULL,
                    album TEXT NOT NULL DEFAULT '',
                    album_artist TEXT NOT NULL DEFAULT '',
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    track_number INTEGER NOT NULL DEFAULT 1,
                    total_tracks INTEGER NOT NULL DEFAULT 1,
                    disc_number INTEGER NOT NULL DEFAULT 1,
                    release_year TEXT,
                    isrc TEXT,
                    genre TEXT,
                    cover_url TEXT,
                    favorite INTEGER NOT NULL DEFAULT 0,
                    file_size INTEGER,
                    modified_ns INTEGER,
                    missing INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS tracks_title_idx ON tracks(title COLLATE NOCASE);
                CREATE INDEX IF NOT EXISTS tracks_album_idx ON tracks(album COLLATE NOCASE);
                CREATE TABLE IF NOT EXISTS playlists (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    source_url TEXT NOT NULL DEFAULT '',
                    source_type TEXT NOT NULL DEFAULT 'local',
                    author TEXT NOT NULL DEFAULT '',
                    cover_url TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS playlist_tracks (
                    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
                    track_id INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
                    position INTEGER NOT NULL,
                    PRIMARY KEY (playlist_id, track_id)
                );
                CREATE INDEX IF NOT EXISTS playlist_tracks_order_idx
                    ON playlist_tracks(playlist_id, position);
                """
            )
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > self.SCHEMA_VERSION:
                raise LibraryError(
                    f"Library database version {version} is newer than supported "
                    f"version {self.SCHEMA_VERSION}"
                )
            connection.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")

    def _stored_path(self, path: Path | str) -> str:
        resolved = Path(path).expanduser().resolve()
        try:
            return resolved.relative_to(self.root).as_posix()
        except ValueError:
            return str(resolved)

    def _absolute_path(self, stored: Optional[str]) -> Optional[Path]:
        if not stored:
            return None
        path = Path(stored)
        return path if path.is_absolute() else self.root / path

    @staticmethod
    def _source_key(metadata: TrackMetadata) -> Optional[str]:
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
                (source_key, stored_path, *values, file_size, modified_ns, existing["id"]),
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

    def list_tracks(
        self,
        query: str = "",
        *,
        favorites_only: bool = False,
        include_missing: bool = False,
        limit: Optional[int] = 500,
        offset: int = 0,
    ) -> list[LibraryItem]:
        clauses = []
        values: list[object] = []
        if not include_missing:
            clauses.append("missing = 0")
        if favorites_only:
            clauses.append("favorite = 1")
        if query.strip():
            clauses.append(
                "instr(lower(title || ' ' || artists_json || ' ' || album), lower(?)) > 0"
            )
            values.append(query.strip())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        pagination = ""
        if limit is not None:
            pagination = "LIMIT ? OFFSET ?"
            values.extend(
                [max(1, min(int(limit), 5000)), max(0, int(offset))]
            )
        with self._connection() as connection:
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
                "SELECT artists_json, album, album_artist FROM tracks "
                "WHERE missing = 0"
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
            names = [name.strip().casefold() for name in metadata.artists if name.strip()]
            if not names and metadata.album_artist:
                names = [metadata.album_artist.strip().casefold()]
            if target in names:
                matches.append(item)
        return matches

    def get_track(self, track_id: int) -> Optional[LibraryItem]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM tracks WHERE id = ?", (int(track_id),)
            ).fetchone()
        return self._item(row, self.root) if row else None

    def find_track_by_path(self, path: Path | str) -> Optional[LibraryItem]:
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
            cursor = connection.execute("DELETE FROM tracks WHERE id = ?", (int(track_id),))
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
        from openaudio.core.tagger import AudioTagger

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
            if old_value != (
                tuple(metadata.artists) if name == "artists" else getattr(metadata, name)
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
                SELECT p.id, p.name, p.source_url, p.source_type, COUNT(pt.track_id) AS count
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
