import json
from pathlib import Path

from openaudio.config import schema
from openaudio.core import config


def test_save_and_load_opt_in_toml_with_backup(tmp_path, monkeypatch):
    toml_file = tmp_path / "config.toml"
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", toml_file)

    saved = config.save_config({"format": "flac", "fetch_lyrics": "0"})

    assert saved == toml_file
    raw = schema.loads_toml(toml_file.read_text(encoding="utf-8"))
    assert raw == {"format": "flac", "fetch_lyrics": "0"}

    loaded = config.load_config()
    assert loaded["format"] == "flac"
    assert loaded["fetch_lyrics"] is False
    assert loaded["bitrate"] == config.DEFAULT_CONFIG["bitrate"]
    assert loaded["naming_template"] == "{title}"

    config.save_config({"format": "wav"})
    backup = tmp_path / "config.toml.bak"
    assert backup.is_file()
    assert schema.loads_toml(backup.read_text(encoding="utf-8")) == {
        "format": "flac",
        "fetch_lyrics": "0",
    }
    assert config.load_config()["format"] == "wav"


def test_config_format_env_selects_sibling_toml_opt_in(tmp_path, monkeypatch):
    json_file = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", json_file)
    monkeypatch.setenv("OPENAUDIO_CONFIG_FORMAT", "toml")

    loaded = config.load_config()

    toml_file = tmp_path / "config.toml"
    assert loaded == config.DEFAULT_CONFIG
    assert toml_file.is_file()
    assert not json_file.exists()

    config.save_config({"format": "wav"})
    assert not json_file.exists()
    assert schema.loads_toml(toml_file.read_text(encoding="utf-8")) == {
        "format": "wav"
    }


def test_existing_sibling_toml_is_detected_when_json_missing(tmp_path, monkeypatch):
    json_file = tmp_path / "config.json"
    toml_file = tmp_path / "config.toml"
    toml_file.write_text(
        'config_version = 1\nformat = "flac"\nsearch_source = "ytmusic"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", json_file)

    loaded = config.load_config()

    assert loaded["format"] == "flac"
    assert loaded["search_source"] == "ytmusic"
    assert not json_file.exists()


def test_corrupt_toml_falls_back_to_toml_backup(tmp_path, monkeypatch):
    toml_file = tmp_path / "config.toml"
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", toml_file)
    config.save_config({"format": "flac"})
    config.save_config({"format": "wav"})
    toml_file.write_text("broken = [", encoding="utf-8")

    assert config.load_config()["format"] == "flac"


def test_env_overrides_precedence_file_then_env_then_cli(tmp_path, monkeypatch):
    config_file = tmp_path / "config.json"
    config_file.write_text(
        json.dumps(
            {
                "format": "wav",
                "output_dir": str(tmp_path / "file-music"),
                "fetch_lyrics": True,
                "concurrent_downloads": 2,
                "max_retries": 1,
                "search_source": "ytmusic",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", config_file)
    env_music = tmp_path / "env-music"
    cli_music = tmp_path / "cli-music"
    monkeypatch.setenv("OPENAUDIO_FORMAT", "flac")
    monkeypatch.setenv("OPENAUDIO_OUTPUT_DIR", str(env_music))
    monkeypatch.setenv("OPENAUDIO_FETCH_LYRICS", "0")
    monkeypatch.setenv("OPENAUDIO_CONCURRENT_DOWNLOADS", "4")
    monkeypatch.setenv("OPENAUDIO_MAX_RETRIES", "5")
    monkeypatch.setenv("OPENAUDIO_SEARCH_SOURCE", "SPOTIFY")

    loaded = config.load_config()
    assert loaded["format"] == "flac"
    assert loaded["fetch_lyrics"] is False
    assert loaded["search_source"] == "spotify"
    options = config.get_download_options()
    assert options.format == "flac"
    assert options.output_dir == env_music
    assert options.fetch_lyrics is False
    assert options.concurrent_downloads == 4
    assert options.max_retries == 5
    assert config.get_search_source() == "spotify"

    cli_options = config.get_download_options(
        {
            "format": "mp3",
            "output_dir": str(cli_music),
            "fetch_lyrics": True,
            "concurrent_downloads": 1,
        }
    )
    assert cli_options.format == "mp3"
    assert cli_options.output_dir == cli_music
    assert cli_options.fetch_lyrics is True
    assert cli_options.concurrent_downloads == 1
    assert cli_options.max_retries == 5


def test_env_overrides_apply_when_load_config_is_patched(monkeypatch):
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {**config.DEFAULT_CONFIG, "format": "wav"},
    )
    monkeypatch.setenv("OPENAUDIO_FORMAT", "flac")
    monkeypatch.setenv("OPENAUDIO_SAVE_LRC", "yes")

    options = config.get_download_options()

    assert options.format == "flac"
    assert options.save_lrc is True


def test_invalid_env_search_source_falls_back_to_auto(monkeypatch):
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {**config.DEFAULT_CONFIG, "search_source": "ytmusic"},
    )
    monkeypatch.setenv("OPENAUDIO_SEARCH_SOURCE", "unknown")

    assert config.get_search_source() == "auto"


def test_import_time_config_path_env_overrides(monkeypatch):
    import subprocess
    import sys

    environment = dict(__import__("os").environ)
    environment["PYTHONPATH"] = str(Path.cwd() / "src")
    custom_dir = Path.cwd() / ".cache" / "env-config-dir"
    environment["OPENAUDIO_CONFIG_DIR"] = str(custom_dir)
    environment["OPENAUDIO_CONFIG_FILE"] = str(custom_dir / "custom.json")
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from openaudio.core import config; "
                "print(config.CONFIG_DIR); print(config.CONFIG_FILE)"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )
    assert result.stdout.splitlines() == [
        str(custom_dir),
        str(custom_dir / "custom.json"),
    ]
