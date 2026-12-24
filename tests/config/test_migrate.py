import json
from pathlib import Path

import pytest

from openaudio.config import migrate, paths, schema
from openaudio.domain.errors import ConfigurationError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_read_raw_config_handles_missing_invalid_and_valid_files(tmp_path):
    missing = tmp_path / "missing.json"
    invalid = tmp_path / "config.json"
    invalid.write_text("{broken", encoding="utf-8")
    valid = tmp_path / "config.toml"
    valid.write_text('config_version = 1\nformat = "flac"\n', encoding="utf-8")

    assert migrate.read_raw_config(missing) is None
    assert migrate.read_raw_config(invalid) is None
    assert migrate.read_raw_config(valid) == {"format": "flac"}


def test_write_config_file_backs_up_previous_parseable_copy(tmp_path):
    target = tmp_path / "config.json"
    migrate.write_config_file(target, {"format": "mp3"}, normalize=False)
    migrate.write_config_file(target, {"format": "flac"}, normalize=False)

    assert json.loads(target.read_text(encoding="utf-8")) == {"format": "flac"}
    backup = tmp_path / "config.bak"
    assert backup.is_file()
    assert json.loads(backup.read_text(encoding="utf-8")) == {"format": "mp3"}
    assert not list(tmp_path.glob("*.tmp"))


def test_write_config_file_does_not_replace_good_backup_with_corrupt_file(tmp_path):
    target = tmp_path / "config.json"
    migrate.write_config_file(target, {"format": "mp3"}, normalize=False)
    migrate.write_config_file(target, {"format": "flac"}, normalize=False)
    target.write_text("not json", encoding="utf-8")

    migrate.write_config_file(target, {"format": "wav"}, normalize=False)

    assert json.loads(target.read_text(encoding="utf-8")) == {"format": "wav"}
    assert json.loads((tmp_path / "config.bak").read_text(encoding="utf-8")) == {
        "format": "mp3"
    }


def test_write_config_file_normalizes_settings_for_toml(tmp_path):
    target = tmp_path / "config.toml"
    migrate.write_config_file(target, {"format": "flac", "fetch_lyrics": "0"})

    stored = schema.loads_toml(target.read_text(encoding="utf-8"))
    assert stored["format"] == "flac"
    assert stored["fetch_lyrics"] is False
    assert stored["bitrate"] == schema.DEFAULT_CONFIG["bitrate"]
    assert migrate.backup_path(target) == tmp_path / "config.toml.bak"


def test_migrate_116_fixture_json_to_toml_with_backups(tmp_path, monkeypatch):
    source = tmp_path / "legacy" / "config.json"
    destination = tmp_path / "legacy" / "config.toml"
    source.parent.mkdir()
    original_text = (FIXTURES / "config_1_1_6.json").read_text(encoding="utf-8")
    source.write_text(original_text, encoding="utf-8")

    written = migrate.migrate_json_to_toml(source, destination)

    assert written == destination
    assert source.read_text(encoding="utf-8") == original_text
    assert (tmp_path / "legacy" / "config.bak").read_text(
        encoding="utf-8"
    ) == original_text
    migrated = schema.normalize_config(
        schema.loads_toml(destination.read_text(encoding="utf-8"))
    )
    original = schema.normalize_config(json.loads(original_text))
    assert migrated == original

    migrate.migrate_json_to_toml(source, destination)
    repeat = schema.normalize_config(
        schema.loads_toml(destination.read_text(encoding="utf-8"))
    )
    assert repeat == original
    assert (tmp_path / "legacy" / "config.toml.bak").is_file()


def test_migrate_json_to_toml_uses_legacy_xdg_paths_by_default(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config_dir = tmp_path / "openaudio"
    config_dir.mkdir()
    legacy_file = config_dir / "config.json"
    legacy_file.write_text(
        (FIXTURES / "config_1_1_6.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    written = migrate.migrate_json_to_toml()

    assert written == config_dir / "config.toml"
    assert written.is_file()
    assert (config_dir / "config.bak").is_file()
    assert paths.legacy_config_toml_file() == written


def test_write_toml_config_uses_explicit_path(tmp_path):
    target = tmp_path / "settings" / "config.toml"

    written = migrate.write_toml_config({"format": "wav"}, target)

    assert written == target
    assert schema.loads_toml(target.read_text(encoding="utf-8"))["format"] == "wav"


def test_migrate_missing_or_unreadable_source_reports_config_error(tmp_path):
    with pytest.raises(ConfigurationError, match="not found"):
        migrate.migrate_json_to_toml(tmp_path / "missing.json", tmp_path / "out.toml")
    corrupt = tmp_path / "config.json"
    corrupt.write_text("{", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="not readable"):
        migrate.migrate_json_to_toml(corrupt, tmp_path / "out.toml")
