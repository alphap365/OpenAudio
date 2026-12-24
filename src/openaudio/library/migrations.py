"""Opt-in, backed-up, transactional library database migrations."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

from openaudio.library import schema
from openaudio.library.schema import LibraryError


@dataclass(frozen=True)
class MigrationResult:
    """Outcome of an explicit library schema migration."""

    database: Path
    from_version: int
    to_version: int
    migrated: bool
    backup_path: Path | None = None
    fts_enabled: bool = False
    dry_run: bool = False


def backup_path(database_path: Path | str, version: int | None = None) -> Path:
    """Return the default backup path for a library database."""

    path = Path(database_path)
    suffix = f".v{version}.bak" if version is not None else ".bak"
    return path.with_name(path.name + suffix)


@contextmanager
def _connect(database: Path) -> Generator[sqlite3.Connection]:
    connection = sqlite3.connect(database, timeout=30)
    try:
        yield connection
    finally:
        connection.close()


def _read_user_version(connection: sqlite3.Connection) -> int:
    return int(connection.execute("PRAGMA user_version").fetchone()[0])


def _copy_database(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(destination.name + ".tmp")
    try:
        with (
            closing(sqlite3.connect(source, timeout=30)) as source_connection,
            closing(sqlite3.connect(temp, timeout=30)) as target_connection,
        ):
            source_connection.backup(target_connection)
        temp.replace(destination)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def backup_database(
    database_path: Path | str, destination: Path | str | None = None
) -> Path:
    """Create a consistent SQLite backup using the online backup API."""

    source = Path(database_path).expanduser()
    if not source.is_file():
        raise LibraryError(f"Library database not found: {source}")
    with closing(sqlite3.connect(source, timeout=30)) as probe:
        version = _read_user_version(probe)
    target = (
        Path(destination).expanduser()
        if destination is not None
        else backup_path(source, version)
    )
    _copy_database(source, target)
    return target


def restore_database_backup(
    backup_path_value: Path | str, database_path: Path | str
) -> Path:
    """Restore a previously created backup over *database_path*."""

    backup = Path(backup_path_value).expanduser()
    destination = Path(database_path).expanduser()
    if not backup.is_file():
        raise LibraryError(f"Library backup not found: {backup}")
    _copy_database(backup, destination)
    return destination


def migrate_database(
    database_path: Path | str,
    *,
    target_version: int = schema.LATEST_SCHEMA_VERSION,
    backup: bool = True,
    backup_destination: Path | str | None = None,
    dry_run: bool = False,
) -> MigrationResult:
    """Migrate a library database to *target_version* (v1 -> v2 adds FTS5).

    Opening a library never calls this automatically. Migrations back up the
    database first, run inside a single ``BEGIN IMMEDIATE`` transaction, and
    tolerate SQLite builds without FTS5 by falling back to substring search.
    """

    database = Path(database_path).expanduser().resolve()
    if not database.is_file():
        raise LibraryError(f"Library database not found: {database}")
    if target_version not in (1, schema.LATEST_SCHEMA_VERSION):
        raise LibraryError(f"Unsupported target schema version: {target_version}")

    with closing(sqlite3.connect(database, timeout=30)) as probe:
        from_version = _read_user_version(probe)
    if from_version > target_version:
        raise LibraryError(
            f"Library database version {from_version} is newer than "
            f"target version {target_version}"
        )
    if from_version == target_version:
        return MigrationResult(
            database=database,
            from_version=from_version,
            to_version=target_version,
            migrated=False,
        )
    if from_version == 0:
        raise LibraryError(
            "Library database has no schema version and cannot be migrated"
        )
    if dry_run:
        return MigrationResult(
            database=database,
            from_version=from_version,
            to_version=target_version,
            migrated=False,
            dry_run=True,
        )

    created_backup: Path | None = None
    if backup:
        created_backup = backup_database(database, backup_destination)

    connection = sqlite3.connect(database, timeout=30, isolation_level=None)
    connection.row_factory = sqlite3.Row
    fts_enabled = False
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("BEGIN IMMEDIATE")
        current = _read_user_version(connection)
        if current > target_version:
            raise LibraryError(
                f"Library database version {current} is newer than "
                f"target version {target_version}"
            )
        schema.create_base_schema(connection)
        if target_version >= 2:
            fts_enabled = schema.create_fts_schema(connection)
        connection.execute(f"PRAGMA user_version = {int(target_version)}")
        connection.execute("COMMIT")
    except Exception:
        try:
            connection.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        connection.close()
        if created_backup is not None:
            try:
                with closing(sqlite3.connect(database, timeout=30)) as check:
                    version_after = _read_user_version(check)
                if version_after != from_version:
                    restore_database_backup(created_backup, database)
            except sqlite3.Error:
                restore_database_backup(created_backup, database)
        raise
    finally:
        try:
            connection.close()
        except sqlite3.Error:
            pass

    return MigrationResult(
        database=database,
        from_version=from_version,
        to_version=target_version,
        migrated=True,
        backup_path=created_backup,
        fts_enabled=fts_enabled,
    )


def migrate_to_v2(
    database_path: Path | str,
    *,
    backup: bool = True,
    backup_destination: Path | str | None = None,
    dry_run: bool = False,
) -> MigrationResult:
    return migrate_database(
        database_path,
        target_version=schema.LATEST_SCHEMA_VERSION,
        backup=backup,
        backup_destination=backup_destination,
        dry_run=dry_run,
    )


__all__ = [
    "MigrationResult",
    "backup_database",
    "backup_path",
    "migrate_database",
    "migrate_to_v2",
    "restore_database_backup",
]
