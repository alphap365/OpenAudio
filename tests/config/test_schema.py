import json
from pathlib import Path

import pytest

from openaudio.config import schema
from openaudio.domain.errors import ConfigurationError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_default_config_has_expected_settings():
    assert schema.DEFAULT_CONFIG["format"] == "mp3"
    assert schema.DEFAULT_CONFIG["search_source"] == "auto"
    assert schema.BOOLEAN_CONFIG_KEYS
    assert set(schema.BOOLEAN_CONFIG_KEYS) <= set(schema.DEFAULT_CONFIG)


def test_coercion_helpers_handle_invalid_and_clamped_values():
    assert schema.coerce_int("7", 3) == 7
    assert schema.coerce_int("nope", 3, minimum=1, maximum=5) == 3
    assert schema.coerce_int(99, 3, minimum=1, maximum=5) == 5
    assert schema.coerce_int(-4, 3, minimum=1) == 1
    assert schema.coerce_float("2.5", 1.2, minimum=0.0) == 2.5
    assert schema.coerce_float("bad", 1.2) == 1.2
    assert schema.coerce_float(-1, 1.2, minimum=0.0) == 0.0
    assert schema.coerce_bool("YES", False) is True
    assert schema.coerce_bool("off", True) is False
    assert schema.coerce_bool("", True) is True
    assert schema.coerce_bool(None, False) is False
    assert (
        schema.coerce_choice(" SPOTIFY ", "auto", schema.SUPPORTED_SEARCH_SOURCES)
        == "spotify"
    )
    assert (
        schema.coerce_choice("bogus", "auto", schema.SUPPORTED_SEARCH_SOURCES) == "auto"
    )


def test_normalize_config_merges_defaults_and_normalizes_known_fields():
    normalized = schema.normalize_config(
        {
            "format": "flac",
            "save_lrc": "yes",
            "overwrite": 1,
            "scan_library_on_start": "off",
            "search_source": "YTMUSIC",
            "cookie_file": "  ~/cookies.txt  ",
            "archive_file": None,
        }
    )

    assert normalized["format"] == "flac"
    assert normalized["bitrate"] == schema.DEFAULT_CONFIG["bitrate"]
    assert normalized["save_lrc"] is True
    assert normalized["overwrite"] is True
    assert normalized["scan_library_on_start"] is False
    assert normalized["search_source"] == "ytmusic"
    assert normalized["cookie_file"] == "~/cookies.txt"
    assert normalized["archive_file"] == ""


def test_normalize_config_rejects_unknown_search_source():
    assert (
        schema.normalize_config({"search_source": "musicbrainz"})["search_source"]
        == "auto"
    )


def test_toml_round_trip_supports_nested_values_and_quoted_keys():
    data = {
        "format": "flac",
        "save_lrc": True,
        "max_retries": 4,
        "rate_limit_delay": 0.75,
        "output_dir": "C:\\Music\\OpenAudio",
        "quoted key": "value",
        "extensions": ["mp3", "flac"],
    }

    encoded = schema.dumps_toml(data)
    decoded = schema.loads_toml(encoded)

    assert "config_version = 1" in encoded
    assert '"quoted key" = "value"' in encoded
    assert decoded == data


def test_toml_ignores_and_validates_config_version():
    assert schema.loads_toml('config_version = 1\nformat = "flac"\n') == {
        "format": "flac"
    }
    with pytest.raises(
        ConfigurationError, match="Unsupported configuration schema version"
    ):
        schema.loads_toml('config_version = 99\nformat = "flac"\n')
    with pytest.raises(
        ConfigurationError, match="Unsupported configuration schema version"
    ):
        schema.loads_toml("config_version = true\n")


def test_toml_serialization_rejects_unsupported_values():
    with pytest.raises(ConfigurationError, match="Unsupported config value"):
        schema.dumps_toml({"nested": {"key": "value"}})


def test_toml_parsing_reports_invalid_syntax():
    with pytest.raises(ConfigurationError, match="Invalid TOML configuration"):
        schema.loads_toml("format = [")


def test_json_codecs_validate_objects():
    encoded = schema.dumps_json({"format": "flac"})
    assert json.loads(encoded) == {"format": "flac"}
    assert schema.loads_json(encoded) == {"format": "flac"}
    for bad in ("[]", "not json"):
        with pytest.raises(ConfigurationError):
            schema.loads_json(bad)


def test_env_config_overrides_only_reads_setting_variables(monkeypatch):
    for variable in (
        "OPENAUDIO_FORMAT",
        "OPENAUDIO_FETCH_LYRICS",
        "OPENAUDIO_CONFIG_DIR",
        "OPENAUDIO_CONFIG_FORMAT",
        "OPENAUDIO_DATA_DIR",
    ):
        monkeypatch.delenv(variable, raising=False)
    environ = {
        "OPENAUDIO_FORMAT": "flac",
        "OPENAUDIO_FETCH_LYRICS": "0",
        "OPENAUDIO_UNRELATED": "ignored",
        "OPENAUDIO_CONFIG_DIR": "/tmp/config",
        "OPENAUDIO_DATA_DIR": "/tmp/data",
    }

    assert schema.env_config_overrides(environ) == {
        "format": "flac",
        "fetch_lyrics": "0",
    }
    assert (
        schema.config_env_name("concurrent_downloads")
        == "OPENAUDIO_CONCURRENT_DOWNLOADS"
    )


def test_116_config_fixture_loads_and_normalizes():
    raw = json.loads((FIXTURES / "config_1_1_6.json").read_text(encoding="utf-8"))
    normalized = schema.normalize_config(raw)

    assert normalized["format"] == "flac"
    assert normalized["search_source"] == "spotify"
    assert normalized["save_m3u"] is True
    assert normalized["concurrent_downloads"] == 2
    assert normalized["spotify_client_secret"] == "fixture-spotify-secret"
