import json
from pathlib import Path

from openaudio.core import config


def test_load_config_merges_saved_values_with_defaults(config_file):
    config_file.write_text(json.dumps({"format": "flac"}), encoding="utf-8")

    loaded = config.load_config()

    assert loaded["format"] == "flac"
    assert loaded["fetch_lyrics"] == config.DEFAULT_CONFIG["fetch_lyrics"]


def test_get_download_options_applies_overrides_and_clamps_concurrency(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {
            **config.DEFAULT_CONFIG,
            "output_dir": str(tmp_path),
            "concurrent_downloads": 2,
        },
    )

    options = config.get_download_options(
        {"format": "flac", "concurrent_downloads": 99}
    )

    assert options.format == "flac"
    assert options.output_dir == tmp_path
    assert options.concurrent_downloads == 5


def test_get_download_options_reads_cookie_archive_and_m3u_settings(config_file):
    config_file.write_text(
        json.dumps(
            {
                "output_dir": str(config_file.parent),
                "cookie_file": "~/cookies.txt",
                "archive_file": "~/archive.txt",
                "save_m3u": "true",
            }
        ),
        encoding="utf-8",
    )

    options = config.get_download_options()

    assert options.cookie_file == Path("~/cookies.txt").expanduser()
    assert options.archive_file == Path("~/archive.txt").expanduser()
    assert options.save_m3u is True


def test_get_download_options_treats_blank_paths_as_unset(config_file):
    config_file.write_text(
        json.dumps({"cookie_file": "  ", "archive_file": "", "save_m3u": "false"}),
        encoding="utf-8",
    )

    options = config.get_download_options()

    assert options.cookie_file is None
    assert options.archive_file is None
    assert options.save_m3u is False


def test_get_download_options_migrates_legacy_default_filename(monkeypatch):
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {
            **config.DEFAULT_CONFIG,
            "naming_template": config.LEGACY_DEFAULT_NAMING_TEMPLATE,
        },
    )

    assert config.get_download_options().naming_template == "{title}"


def test_get_download_options_falls_back_for_invalid_values(monkeypatch):
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {
            **config.DEFAULT_CONFIG,
            "format": "ogg",
            "rate_limit_delay": "not-a-number",
            "max_retries": "many",
            "concurrent_downloads": "nope",
            "output_dir": None,
        },
    )

    options = config.get_download_options()

    assert options.format == "mp3"
    assert options.rate_limit_delay == 1.2
    assert options.max_retries == 3
    assert options.concurrent_downloads == 3
    assert options.output_dir == config.get_default_music_dir()


def test_load_config_normalizes_search_source(config_file):
    config_file.write_text(json.dumps({"search_source": "SPOTIFY"}), encoding="utf-8")

    assert config.load_config()["search_source"] == "spotify"


def test_load_config_rejects_unknown_search_source(config_file):
    config_file.write_text(
        json.dumps({"search_source": "musicbrainz"}), encoding="utf-8"
    )

    assert config.load_config()["search_source"] == "auto"


def test_load_config_normalizes_new_library_settings(config_file):
    config_file.write_text(
        json.dumps(
            {
                "auto_index_downloads": "false",
                "auto_save_playlists": "yes",
                "scan_library_on_start": 0,
            }
        ),
        encoding="utf-8",
    )

    loaded = config.load_config()

    assert loaded["auto_index_downloads"] is False
    assert loaded["auto_save_playlists"] is True
    assert loaded["scan_library_on_start"] is False


def test_save_config_returns_the_primary_config_path(config_file):
    saved_path = config.save_config({"format": "flac"})

    assert saved_path == config_file
    assert json.loads(config_file.read_text(encoding="utf-8")) == {
        "format": "flac"
    }


def test_save_config_returns_fallback_path_when_primary_is_unavailable(
    tmp_path, monkeypatch
):
    blocked_dir = tmp_path / "blocked"
    blocked_dir.write_text("not a directory", encoding="utf-8")
    monkeypatch.setattr(config, "CONFIG_DIR", blocked_dir)
    monkeypatch.setattr(config, "CONFIG_FILE", blocked_dir / "config.json")
    monkeypatch.chdir(tmp_path)

    saved_path = config.save_config({"format": "flac"})

    fallback_path = tmp_path / "openaudio_config.json"
    assert saved_path == fallback_path
    assert json.loads(fallback_path.read_text(encoding="utf-8")) == {
        "format": "flac"
    }


def test_get_search_source_reads_config(monkeypatch):
    monkeypatch.setattr(
        config, "load_config", lambda: {"search_source": "ytmusic"}
    )

    assert config.get_search_source() == "ytmusic"


def test_get_search_source_falls_back_for_invalid_value(monkeypatch):
    monkeypatch.setattr(
        config, "load_config", lambda: {"search_source": "bogus"}
    )

    assert config.get_search_source() == "auto"


def test_get_download_options_reads_fill_missing_metadata(monkeypatch):
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {**config.DEFAULT_CONFIG, "fill_missing_metadata": False},
    )

    assert config.get_download_options().fill_missing_metadata is False


def test_load_config_normalizes_all_boolean_settings(config_file):
    config_file.write_text(
        json.dumps(
            {
                "sequential_naming": "false",
                "fetch_lyrics": "0",
                "romanize_lyrics": "no",
                "save_lrc": "yes",
                "embed_cover": "off",
                "overwrite": "true",
                "fill_missing_metadata": "false",
                "save_m3u": "1",
                "mobile_mode": "false",
            }
        ),
        encoding="utf-8",
    )

    loaded = config.load_config()

    assert loaded["sequential_naming"] is False
    assert loaded["fetch_lyrics"] is False
    assert loaded["romanize_lyrics"] is False
    assert loaded["save_lrc"] is True
    assert loaded["embed_cover"] is False
    assert loaded["overwrite"] is True
    assert loaded["fill_missing_metadata"] is False
    assert loaded["save_m3u"] is True
    assert loaded["mobile_mode"] is False


def test_get_download_options_coerces_boolean_overrides(monkeypatch):
    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {**config.DEFAULT_CONFIG, "overwrite": False},
    )

    options = config.get_download_options(
        {"overwrite": "false", "fetch_lyrics": "0", "save_lrc": "true"}
    )

    assert options.overwrite is False
    assert options.fetch_lyrics is False
    assert options.save_lrc is True
