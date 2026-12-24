"""Schema constants, migrations metadata, and FTS helpers for the library DB."""

from __future__ import annotations

import sqlite3

from openaudio.domain.errors import LibraryError as DomainLibraryError

AUDIO_EXTENSIONS = frozenset({".aac", ".flac", ".m4a", ".mp3", ".ogg", ".opus", ".wav"})
DATABASE_FILENAME = ".openaudio-library.sqlite3"

# The 1.1.x line keeps the legacy v1 schema canonical. Schema v2 (FTS5 search)
# ships as an explicit, backed-up, opt-in migration.
SCHEMA_VERSION = 1
LATEST_SCHEMA_VERSION = 2
FTS_TABLE = "tracks_fts"


class LibraryError(DomainLibraryError):
    """Raised when a library operation cannot be completed."""


BASE_SCHEMA_STATEMENTS: tuple[str, ...] = (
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
    )
    """,
    "CREATE INDEX IF NOT EXISTS tracks_title_idx ON tracks(title COLLATE NOCASE)",
    "CREATE INDEX IF NOT EXISTS tracks_album_idx ON tracks(album COLLATE NOCASE)",
    """
    CREATE TABLE IF NOT EXISTS playlists (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL COLLATE NOCASE UNIQUE,
        source_url TEXT NOT NULL DEFAULT '',
        source_type TEXT NOT NULL DEFAULT 'local',
        author TEXT NOT NULL DEFAULT '',
        cover_url TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS playlist_tracks (
        playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
        track_id INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        PRIMARY KEY (playlist_id, track_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS playlist_tracks_order_idx
        ON playlist_tracks(playlist_id, position)
    """,
)

FTS_SCHEMA_STATEMENTS: tuple[str, ...] = (
    f"""
    CREATE VIRTUAL TABLE IF NOT EXISTS {FTS_TABLE} USING fts5(
        title,
        artists_json,
        album,
        content='tracks',
        content_rowid='id',
        tokenize='unicode61'
    )
    """,
    f"""
    CREATE TRIGGER IF NOT EXISTS tracks_fts_ai AFTER INSERT ON tracks BEGIN
        INSERT INTO {FTS_TABLE}(rowid, title, artists_json, album)
        VALUES (new.id, new.title, new.artists_json, new.album);
    END
    """,
    f"""
    CREATE TRIGGER IF NOT EXISTS tracks_fts_ad AFTER DELETE ON tracks BEGIN
        INSERT INTO {FTS_TABLE}({FTS_TABLE}, rowid, title, artists_json, album)
        VALUES ('delete', old.id, old.title, old.artists_json, old.album);
    END
    """,
    f"""
    CREATE TRIGGER IF NOT EXISTS tracks_fts_au AFTER UPDATE ON tracks BEGIN
        INSERT INTO {FTS_TABLE}({FTS_TABLE}, rowid, title, artists_json, album)
        VALUES ('delete', old.id, old.title, old.artists_json, old.album);
        INSERT INTO {FTS_TABLE}(rowid, title, artists_json, album)
        VALUES (new.id, new.title, new.artists_json, new.album);
    END
    """,
)


def create_base_schema(connection: sqlite3.Connection) -> None:
    """Create the v1 tables and indexes if they do not exist yet."""

    for statement in BASE_SCHEMA_STATEMENTS:
        connection.execute(statement)


def table_exists(connection: sqlite3.Connection, name: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table', 'view') AND name=?",
        (name,),
    ).fetchone()
    return row is not None


def has_fts_table(connection: sqlite3.Connection) -> bool:
    return table_exists(connection, FTS_TABLE)


def fts5_available(connection: sqlite3.Connection) -> bool:
    """Return True when this SQLite build can create an FTS5 table."""

    try:
        connection.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS temp._openaudio_fts5_probe "
            "USING fts5(value)"
        )
        connection.execute("DROP TABLE IF EXISTS temp._openaudio_fts5_probe")
    except sqlite3.OperationalError:
        return False
    return True


def create_fts_schema(connection: sqlite3.Connection) -> bool:
    """Install the FTS5 table, sync triggers, and missing rows.

    Returns ``False`` when the SQLite build lacks FTS5 so callers can keep
    using the legacy substring search instead of failing.
    """

    try:
        for statement in FTS_SCHEMA_STATEMENTS:
            connection.execute(statement)
        connection.execute(f"INSERT INTO {FTS_TABLE}({FTS_TABLE}) VALUES ('rebuild')")
    except sqlite3.OperationalError:
        return False
    return True


def build_fts_query(query: str) -> str | None:
    """Translate a user search string into an FTS5 prefix query."""

    tokens = [token for token in query.strip().split() if token]
    if not tokens:
        return None
    parts = []
    for token in tokens:
        escaped = token.replace('"', '""')
        parts.append(f'"{escaped}"*')
    return " AND ".join(parts)


__all__ = [
    "AUDIO_EXTENSIONS",
    "BASE_SCHEMA_STATEMENTS",
    "DATABASE_FILENAME",
    "FTS_SCHEMA_STATEMENTS",
    "FTS_TABLE",
    "LATEST_SCHEMA_VERSION",
    "SCHEMA_VERSION",
    "LibraryError",
    "build_fts_query",
    "create_base_schema",
    "create_fts_schema",
    "fts5_available",
    "has_fts_table",
    "table_exists",
]
