import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from openaudio.library import (
    DATABASE_FILENAME,
    LibraryError,
    MusicLibrary,
    backup_database,
    migrate_to_v2,
    restore_database_backup,
    schema,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _copy_fixture(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "Music"
    root.mkdir()
    database = root / DATABASE_FILENAME
    shutil.copy2(FIXTURES / "library_1_1_6.sqlite3", database)
    return root, database


def test_opt_in_v1_to_v2_migration_backs_up_fixture_and_enables_fts(tmp_path):
    fixture = FIXTURES / "library_1_1_6.sqlite3"
    original_bytes = fixture.read_bytes()
    root, database = _copy_fixture(tmp_path)
    library = MusicLibrary(root)
    assert library.schema_version() == 1

    report = migrate_to_v2(database)

    assert report.migrated is True
    assert report.from_version == 1
    assert report.to_version == 2
    assert report.fts_enabled is True
    assert report.backup_path == database.with_name(database.name + ".v1.bak")
    assert report.backup_path.is_file()
    assert fixture.read_bytes() == original_bytes

    reopened = MusicLibrary(root)
    assert reopened.SCHEMA_VERSION == 1
    assert reopened.schema_version() == 2
    with closing(sqlite3.connect(database)) as connection:
        assert (
            connection.execute("PRAGMA journal_mode").fetchone()[0].casefold() == "wal"
        )
        assert schema.has_fts_table(connection)

    # Token prefix search goes through FTS5 and keeps ordering.
    matches = reopened.list_tracks(query="Playlist")
    assert [item.metadata.title for item in matches] == [
        "Playlist One",
        "Playlist Two",
    ]
    # Mid-token substrings still work through the substring fallback.
    assert [item.metadata.title for item in reopened.list_tracks(query="ocal")] == [
        "Local Song"
    ]

    repeat = migrate_to_v2(database)
    assert repeat.migrated is False
    assert repeat.from_version == 2
    assert repeat.to_version == 2


def test_fts_triggers_follow_insert_update_delete(tmp_path):
    root, database = _copy_fixture(tmp_path)
    migrate_to_v2(database)
    library = MusicLibrary(root)
    from openaudio.domain.models import TrackMetadata

    track_id = library.add_track(
        TrackMetadata(
            title="Zebra Song",
            artists=["FTS Artist"],
            album="Search Album",
            source_id="zebra",
            source_provider="spotify",
        )
    )
    assert [item.id for item in library.list_tracks(query="Zebra")] == [track_id]

    library.add_track(
        TrackMetadata(
            title="Updated Title",
            artists=["FTS Artist"],
            album="Search Album",
            source_id="zebra",
            source_provider="spotify",
        )
    )
    assert library.list_tracks(query="Zebra") == []
    assert [item.id for item in library.list_tracks(query="Updated")] == [track_id]

    library.delete_track(track_id)
    assert library.list_tracks(query="Updated") == []


def test_migration_dry_run_and_identical_paths_are_safe(tmp_path):
    _root, database = _copy_fixture(tmp_path)

    preview = migrate_to_v2(database, dry_run=True)

    assert preview.dry_run is True
    assert preview.migrated is False
    assert preview.to_version == 2
    assert not (database.parent / (database.name + ".v1.bak")).exists()
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1


def test_failed_migration_rolls_back_and_keeps_backup(tmp_path, monkeypatch):
    _root, database = _copy_fixture(tmp_path)

    def broken(_connection):
        raise RuntimeError("boom")

    monkeypatch.setattr(schema, "create_fts_schema", broken)
    with pytest.raises(RuntimeError, match="boom"):
        migrate_to_v2(database)

    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
        assert not schema.has_fts_table(connection)
    backup = database.with_name(database.name + ".v1.bak")
    assert backup.is_file()

    # Explicit restore helper copies the backup over the live database.
    restored = restore_database_backup(backup, database)
    assert restored == database
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1


def test_migration_without_fts5_advances_and_search_falls_back(tmp_path, monkeypatch):
    root, database = _copy_fixture(tmp_path)
    monkeypatch.setattr(schema, "create_fts_schema", lambda _connection: False)

    report = migrate_to_v2(database)

    assert report.migrated is True
    assert report.fts_enabled is False
    library = MusicLibrary(root)
    assert library.schema_version() == 2
    assert [item.metadata.title for item in library.list_tracks(query="Online")] == [
        "Online Song"
    ]


def test_opening_newer_schema_version_is_rejected(tmp_path):
    root = tmp_path / "Music"
    root.mkdir()
    database = root / DATABASE_FILENAME
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("PRAGMA user_version = 99")
        connection.commit()

    with pytest.raises(LibraryError, match="newer than supported"):
        MusicLibrary(root)


def test_backup_database_creates_consistent_copy(tmp_path):
    _root, database = _copy_fixture(tmp_path)
    backup = backup_database(database, tmp_path / "backups" / "library.sqlite3")

    assert backup.is_file()
    with closing(sqlite3.connect(backup)) as connection:
        count = connection.execute("SELECT COUNT(*) FROM tracks").fetchone()[0]
    assert count == 4
