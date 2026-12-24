import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from openaudio.config import migrate, paths, schema
from openaudio.domain.errors import ConfigurationError, LibraryError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _write_legacy_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    legacy_dir = tmp_path / "xdg" / "openaudio"
    legacy_dir.mkdir(parents=True)
    legacy_file = legacy_dir / "config.json"
    legacy_file.write_text(
        (FIXTURES / "config_1_1_6.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return legacy_file


def test_platform_config_migration_honors_env_and_keeps_legacy(tmp_path, monkeypatch):
    legacy_file = _write_legacy_config(tmp_path, monkeypatch)
    original_text = legacy_file.read_text(encoding="utf-8")
    monkeypatch.setenv("OPENAUDIO_CONFIG_DIR", str(tmp_path / "platform-config"))
    destination = paths.config_file()

    preview = migrate.migrate_config_to_platform(dry_run=True)

    assert preview.dry_run is True
    assert preview.migrated is False
    assert not destination.exists()
    assert not (legacy_file.parent / "config.bak").exists()

    report = migrate.migrate_config_to_platform()

    assert report.migrated is True
    assert report.destination == destination
    assert destination.is_file()
    migrated = schema.normalize_config(
        json.loads(destination.read_text(encoding="utf-8"))
    )
    original = schema.normalize_config(json.loads(original_text))
    assert migrated == original
    assert legacy_file.read_text(encoding="utf-8") == original_text
    assert (legacy_file.parent / "config.bak").is_file()
    assert any(path.is_file() for path in report.backup_paths)

    # Re-running is safe and backs up the previous platform copy.
    destination.write_text('{"format": "wav"}', encoding="utf-8")
    second = migrate.migrate_config_to_platform()
    assert second.migrated is True
    assert (destination.parent / "config.bak").is_file()
    assert (
        schema.normalize_config(json.loads(destination.read_text(encoding="utf-8")))
        == original
    )


def test_platform_config_migration_skips_missing_and_same_path(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("OPENAUDIO_CONFIG_DIR", str(tmp_path / "platform-config"))
    with pytest.raises(ConfigurationError, match="not found"):
        migrate.migrate_config_to_platform()

    legacy_file = _write_legacy_config(tmp_path, monkeypatch)
    monkeypatch.setenv("OPENAUDIO_CONFIG_FILE", str(legacy_file))
    report = migrate.migrate_config_to_platform()
    assert report.migrated is False
    assert report.skipped_reason == "already at destination"


def test_library_database_path_migration_backs_up_and_preserves_data(
    tmp_path, monkeypatch
):
    legacy_root = tmp_path / "Music"
    legacy_root.mkdir()
    legacy_db = legacy_root / ".openaudio-library.sqlite3"
    shutil.copy2(FIXTURES / "library_1_1_6.sqlite3", legacy_db)
    monkeypatch.setenv("OPENAUDIO_DATA_DIR", str(tmp_path / "data"))
    destination = paths.library_database_file()

    preview = migrate.migrate_library_database_to_platform(legacy_db, dry_run=True)
    assert preview.dry_run is True
    assert not destination.exists()

    report = migrate.migrate_library_database_to_platform(legacy_db)
    assert report.migrated is True
    assert report.destination == destination
    assert destination.is_file()
    assert legacy_db.is_file()
    with closing(sqlite3.connect(destination)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM tracks").fetchone()[0] == 4

    # A second migration backs up the previous platform copy.
    report_again = migrate.migrate_library_database_to_platform(legacy_db)
    backup = destination.with_name(destination.name + ".bak")
    assert report_again.migrated is True
    assert backup.is_file()
    assert backup in report_again.backup_paths

    same = migrate.migrate_library_database_to_platform(
        legacy_db, destination=legacy_db
    )
    assert same.migrated is False
    assert same.skipped_reason == "already at destination"

    with pytest.raises(LibraryError, match="not found"):
        migrate.migrate_library_database_to_platform(tmp_path / "missing.sqlite3")


def test_migrate_all_reports_missing_data_then_runs_dry_run_and_migration(
    tmp_path, monkeypatch
):
    legacy_file = _write_legacy_config(tmp_path, monkeypatch)
    legacy_root = tmp_path / "Music"
    legacy_root.mkdir()
    legacy_db = legacy_root / ".openaudio-library.sqlite3"
    shutil.copy2(FIXTURES / "library_1_1_6.sqlite3", legacy_db)
    monkeypatch.setenv("OPENAUDIO_CONFIG_DIR", str(tmp_path / "platform-config"))
    monkeypatch.setenv("OPENAUDIO_DATA_DIR", str(tmp_path / "data"))

    empty_reports = migrate.migrate_all(
        library_database=tmp_path / "missing.sqlite3", dry_run=True
    )
    assert [report.kind for report in empty_reports] == ["config", "library"]
    assert empty_reports[0].dry_run is True
    assert empty_reports[0].skipped_reason is None
    assert empty_reports[1].skipped_reason is not None

    preview = migrate.migrate_all(library_database=legacy_db, dry_run=True)
    assert all(report.dry_run for report in preview)
    assert not paths.config_file().exists()
    assert not paths.library_database_file().exists()

    applied = migrate.migrate_all(library_database=legacy_db)
    assert all(report.migrated for report in applied)
    assert paths.config_file().is_file()
    assert paths.library_database_file().is_file()
    assert legacy_file.is_file()
    assert legacy_db.is_file()
