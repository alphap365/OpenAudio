"""Read, write, and migrate configuration files (legacy JSON and opt-in TOML)."""

from __future__ import annotations

import shutil
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openaudio.config import paths, schema
from openaudio.domain.errors import ConfigurationError, LibraryError


@dataclass(frozen=True)
class MigrationReport:
    """Result of an opt-in config or data-location migration."""

    kind: str
    source: Path
    destination: Path
    migrated: bool
    dry_run: bool = False
    backup_paths: tuple[Path, ...] = ()
    skipped_reason: str | None = None


def _format_for(path: Path) -> str:
    lowered = path.name.lower()
    if path.suffix.lower() == ".toml" or lowered.endswith(".toml.bak"):
        return "toml"
    return "json"


def backup_path(path: Path | str) -> Path:
    """Return the backup path for a config file.

    Legacy JSON keeps ``config.bak`` alongside ``config.json`` for compatibility
    with 1.1.6 recovery. TOML uses ``config.toml.bak`` so migrating between the
    two formats in one directory never clobbers the JSON backup.
    """

    file_path = Path(path)
    if file_path.suffix.lower() == ".toml":
        return file_path.with_name(file_path.name + ".bak")
    return file_path.with_suffix(".bak")


def read_raw_config(path: Path | str) -> dict[str, Any] | None:
    """Read JSON or TOML by suffix; return None when missing or unreadable."""

    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    try:
        if _format_for(file_path) == "toml":
            return schema.loads_toml(text)
        return schema.loads_json(text)
    except ConfigurationError:
        return None


def write_config_file(
    path: Path | str,
    config: Mapping[str, Any],
    *,
    backup: bool = True,
    normalize: bool = True,
) -> Path:
    """Atomically write a config file, backing up the previous parseable copy.

    Serialization errors raise ``ConfigurationError``; filesystem errors raise
    ``OSError`` so callers can apply their own fallback policy.
    """

    destination = Path(path)
    fmt = _format_for(destination)
    payload_data = schema.normalize_config(config) if normalize else dict(config)
    if fmt == "toml":
        payload = schema.dumps_toml(payload_data)
    else:
        payload = schema.dumps_json(payload_data)

    destination.parent.mkdir(parents=True, exist_ok=True)
    if backup and read_raw_config(destination) is not None:
        try:
            shutil.copy2(destination, backup_path(destination))
        except OSError:
            pass
    tmp_path = destination.with_name(destination.name + ".tmp")
    try:
        tmp_path.write_text(payload, encoding="utf-8", newline="\n")
        tmp_path.replace(destination)
    except OSError:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return destination


def write_toml_config(
    config: Mapping[str, Any],
    path: Path | str | None = None,
    *,
    backup: bool = True,
) -> Path:
    """Write TOML to an explicit path or the opt-in legacy config location."""

    destination = Path(path) if path is not None else paths.legacy_config_toml_file()
    return write_config_file(destination, config, backup=backup, normalize=True)


def migrate_json_to_toml(
    source: Path | str | None = None,
    destination: Path | str | None = None,
    *,
    backup_source: bool = True,
) -> Path:
    """Convert a legacy JSON config to TOML, keeping backups."""

    source_path = Path(source) if source is not None else paths.legacy_config_file()
    if not source_path.is_file():
        raise ConfigurationError(f"Legacy JSON configuration not found: {source_path}")
    raw = read_raw_config(source_path)
    if raw is None:
        raise ConfigurationError(
            f"Legacy JSON configuration is not readable: {source_path}"
        )
    normalized = schema.normalize_config(raw)
    dest_path = (
        Path(destination)
        if destination is not None
        else paths.legacy_config_toml_file()
    )
    written = write_config_file(dest_path, normalized, backup=True, normalize=False)
    if backup_source:
        try:
            shutil.copy2(source_path, backup_path(source_path))
        except OSError:
            pass
    return written


def migrate_config_to_platform(
    source: Path | str | None = None,
    destination: Path | str | None = None,
    *,
    backup: bool = True,
    dry_run: bool = False,
) -> MigrationReport:
    """Copy the legacy JSON config to the platform config path (opt-in).

    The legacy file is left in place and untouched; the destination honors
    ``OPENAUDIO_CONFIG_DIR`` / ``OPENAUDIO_CONFIG_FILE`` overrides.
    """

    source_path = (
        Path(source).expanduser() if source is not None else paths.legacy_config_file()
    )
    destination_path = (
        Path(destination).expanduser()
        if destination is not None
        else paths.config_file()
    )
    resolved_source = source_path.resolve()
    resolved_destination = destination_path.resolve()
    if resolved_source == resolved_destination:
        return MigrationReport(
            kind="config",
            source=source_path,
            destination=destination_path,
            migrated=False,
            dry_run=dry_run,
            skipped_reason="already at destination",
        )
    if not source_path.is_file():
        raise ConfigurationError(f"Legacy configuration not found: {source_path}")
    raw = read_raw_config(source_path)
    if raw is None:
        raise ConfigurationError(f"Legacy configuration is not readable: {source_path}")
    normalized = schema.normalize_config(raw)
    if dry_run:
        return MigrationReport(
            kind="config",
            source=source_path,
            destination=destination_path,
            migrated=False,
            dry_run=True,
        )

    backups: list[Path] = []
    if backup:
        source_backup = backup_path(source_path)
        try:
            shutil.copy2(source_path, source_backup)
            backups.append(source_backup)
        except OSError:
            pass
        if read_raw_config(destination_path) is not None:
            destination_backup = backup_path(destination_path)
            if destination_backup not in backups:
                backups.append(destination_backup)
    written = write_config_file(
        destination_path, normalized, backup=backup, normalize=False
    )
    return MigrationReport(
        kind="config",
        source=source_path,
        destination=written,
        migrated=True,
        backup_paths=tuple(backups),
    )


def _copy_sqlite_database(source: Path, destination: Path) -> None:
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


def migrate_library_database_to_platform(
    legacy_database: Path | str,
    destination: Path | str | None = None,
    *,
    backup: bool = True,
    dry_run: bool = False,
) -> MigrationReport:
    """Copy a legacy in-folder library DB to the platform data directory.

    The legacy DB remains canonical until a later release explicitly switches
    readers; this helper only creates the platform copy with backups.
    """

    source_path = Path(legacy_database).expanduser()
    destination_path = (
        Path(destination).expanduser()
        if destination is not None
        else paths.library_database_file()
    )
    if source_path.resolve() == destination_path.resolve():
        return MigrationReport(
            kind="library",
            source=source_path,
            destination=destination_path,
            migrated=False,
            dry_run=dry_run,
            skipped_reason="already at destination",
        )
    if not source_path.is_file():
        raise LibraryError(f"Legacy library database not found: {source_path}")
    if dry_run:
        return MigrationReport(
            kind="library",
            source=source_path,
            destination=destination_path,
            migrated=False,
            dry_run=True,
        )

    backups: list[Path] = []
    if backup and destination_path.is_file():
        destination_backup = destination_path.with_name(destination_path.name + ".bak")
        _copy_sqlite_database(destination_path, destination_backup)
        backups.append(destination_backup)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    temp = destination_path.with_name(destination_path.name + ".tmp")
    try:
        with (
            closing(sqlite3.connect(source_path, timeout=30)) as source_connection,
            closing(sqlite3.connect(temp, timeout=30)) as target_connection,
        ):
            source_connection.backup(target_connection)
        temp.replace(destination_path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    return MigrationReport(
        kind="library",
        source=source_path,
        destination=destination_path,
        migrated=True,
        backup_paths=tuple(backups),
    )


def _legacy_library_database_hint() -> Path:
    raw = read_raw_config(paths.legacy_config_file()) or {}
    output_dir = raw.get("output_dir")
    if isinstance(output_dir, str) and output_dir.strip():
        root = Path(output_dir).expanduser()
    else:
        from openaudio.utils.system import get_default_music_dir

        root = Path(get_default_music_dir())
    return root / ".openaudio-library.sqlite3"


def migrate_all(
    *,
    library_database: Path | str | None = None,
    destination_config: Path | str | None = None,
    destination_library: Path | str | None = None,
    backup: bool = True,
    dry_run: bool = False,
) -> list[MigrationReport]:
    """Plan or run opt-in config and library path migrations.

    Missing legacy data is reported as skipped rather than raised, making this
    suitable for a dry-run/doctor style summary.
    """

    reports: list[MigrationReport] = []
    try:
        reports.append(
            migrate_config_to_platform(
                destination=destination_config,
                backup=backup,
                dry_run=dry_run,
            )
        )
    except ConfigurationError as exc:
        reports.append(
            MigrationReport(
                kind="config",
                source=paths.legacy_config_file(),
                destination=(
                    Path(destination_config).expanduser()
                    if destination_config is not None
                    else paths.config_file()
                ),
                migrated=False,
                dry_run=dry_run,
                skipped_reason=str(exc),
            )
        )

    legacy_db = (
        Path(library_database).expanduser()
        if library_database is not None
        else _legacy_library_database_hint()
    )
    destination_db = (
        Path(destination_library).expanduser()
        if destination_library is not None
        else paths.library_database_file()
    )
    try:
        reports.append(
            migrate_library_database_to_platform(
                legacy_db,
                destination=destination_db,
                backup=backup,
                dry_run=dry_run,
            )
        )
    except (LibraryError, ConfigurationError) as exc:
        reports.append(
            MigrationReport(
                kind="library",
                source=legacy_db,
                destination=destination_db,
                migrated=False,
                dry_run=dry_run,
                skipped_reason=str(exc),
            )
        )
    return reports
