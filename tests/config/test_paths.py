from pathlib import Path

from openaudio.config import paths


def test_legacy_paths_respect_xdg_config_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    assert paths.legacy_config_dir() == tmp_path / "openaudio"
    assert paths.legacy_config_file() == tmp_path / "openaudio" / "config.json"
    assert (
        paths.legacy_config_toml_file()
        == tmp_path / "openaudio" / "config.toml"
    )


def test_env_path_overrides_select_storage_locations(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAUDIO_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("OPENAUDIO_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OPENAUDIO_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("OPENAUDIO_LOG_DIR", str(tmp_path / "logs"))

    assert paths.config_dir() == tmp_path / "config"
    assert paths.config_file() == tmp_path / "config" / "config.json"
    assert paths.config_json_file() == tmp_path / "config" / "config.json"
    assert paths.config_toml_file() == tmp_path / "config" / "config.toml"
    assert paths.data_dir() == tmp_path / "data"
    assert paths.cache_dir() == tmp_path / "cache"
    assert paths.log_dir() == tmp_path / "logs"
    assert (
        paths.library_database_file() == tmp_path / "data" / "library.sqlite3"
    )


def test_config_file_override_derives_json_and_toml_paths(monkeypatch, tmp_path):
    custom = tmp_path / "custom" / "settings.toml"
    monkeypatch.setenv("OPENAUDIO_CONFIG_FILE", str(custom))

    assert paths.config_file() == custom
    assert paths.config_toml_file() == custom
    assert paths.config_json_file() == custom.with_suffix(".json")


def test_env_paths_expand_user(monkeypatch):
    monkeypatch.setenv("OPENAUDIO_CACHE_DIR", "~/openaudio-cache")
    assert paths.cache_dir() == Path("~/openaudio-cache").expanduser()


def test_platform_helpers_return_openaudio_specific_directories(monkeypatch):
    for variable in (
        "OPENAUDIO_CONFIG_DIR",
        "OPENAUDIO_DATA_DIR",
        "OPENAUDIO_CACHE_DIR",
        "OPENAUDIO_LOG_DIR",
    ):
        monkeypatch.delenv(variable, raising=False)

    for helper in (
        paths.config_dir,
        paths.data_dir,
        paths.cache_dir,
        paths.log_dir,
    ):
        resolved = helper()
        assert paths.APP_NAME in resolved.parts
        assert resolved.is_absolute()
