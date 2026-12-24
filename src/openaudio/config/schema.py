"""Configuration schema, coercion helpers, defaults, and TOML codecs."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from typing import Any

from openaudio.domain.errors import ConfigurationError
from openaudio.utils.system import get_default_music_dir

SUPPORTED_FORMATS = ("mp3", "flac", "wav", "opus", "m4a")
SUPPORTED_SEARCH_SOURCES = ("auto", "spotify", "ytmusic")
LEGACY_DEFAULT_NAMING_TEMPLATE = "{index:03d} - {title} - {artist}"
CONFIG_VERSION = 1
CONFIG_VERSION_KEY = "config_version"
ENV_PREFIX = "OPENAUDIO_"

BOOLEAN_CONFIG_KEYS = (
    "sequential_naming",
    "fetch_lyrics",
    "romanize_lyrics",
    "save_lrc",
    "embed_cover",
    "overwrite",
    "fill_missing_metadata",
    "auto_index_downloads",
    "auto_save_playlists",
    "scan_library_on_start",
    "save_m3u",
    "mobile_mode",
)

DEFAULT_CONFIG: dict[str, Any] = {
    "format": "mp3",
    "bitrate": "320k",
    "output_dir": str(get_default_music_dir()),
    "sequential_naming": True,
    "naming_template": "{title}",
    "fetch_lyrics": True,
    "romanize_lyrics": True,
    "save_lrc": False,
    "embed_cover": True,
    "overwrite": False,
    "fill_missing_metadata": True,
    "auto_index_downloads": True,
    "auto_save_playlists": True,
    "scan_library_on_start": False,
    "search_source": "auto",
    "cookie_file": "",
    "archive_file": "",
    "save_m3u": False,
    "max_retries": 3,
    "rate_limit_delay": 1.2,
    "mobile_mode": False,
    "concurrent_downloads": 3,
    "spotify_client_id": "",
    "spotify_client_secret": "",
}


def coerce_int(
    value: Any,
    default: int,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    if maximum is not None:
        result = min(maximum, result)
    return result


def coerce_float(
    value: Any,
    default: float,
    minimum: float | None = None,
) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    return result


def coerce_choice(value: Any, default: str, choices: tuple[str, ...]) -> str:
    text = str(value or "").strip().lower()
    return text if text in choices else default


def coerce_bool(value: Any, default: bool) -> bool:
    if isinstance(value, str):
        text = value.strip().casefold()
        if not text:
            return default
        return text in {"1", "true", "yes", "on"}
    if value is None:
        return default
    return bool(value)


# Backwards-compatible private aliases used by older imports/tests.
_coerce_int = coerce_int
_coerce_float = coerce_float
_coerce_choice = coerce_choice
_coerce_bool = coerce_bool


def normalize_config(data: Mapping[str, Any] | None) -> dict[str, Any]:
    """Merge user values over defaults and normalize known settings."""

    config = dict(DEFAULT_CONFIG)
    if data:
        config.update(data)
    for key in BOOLEAN_CONFIG_KEYS:
        default = bool(DEFAULT_CONFIG.get(key, False))
        config[key] = coerce_bool(config.get(key, default), default)
    config["search_source"] = coerce_choice(
        config.get("search_source"), "auto", SUPPORTED_SEARCH_SOURCES
    )
    for key in ("cookie_file", "archive_file"):
        value = config.get(key)
        config[key] = str(value).strip() if value else ""
    return config


validate_config = normalize_config


def config_env_name(key: str) -> str:
    return f"{ENV_PREFIX}{key.upper()}"


def env_config_overrides(
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return setting overrides from ``OPENAUDIO_*`` environment variables.

    Path variables such as ``OPENAUDIO_CONFIG_DIR`` are intentionally ignored
    here; they select storage locations rather than configuration fields.
    """

    env = os.environ if environ is None else environ
    overrides: dict[str, str] = {}
    for key in DEFAULT_CONFIG:
        name = config_env_name(key)
        if name in env:
            overrides[key] = env[name]
    return overrides


_TOML_BARE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")


def _toml_key(key: str) -> str:
    if _TOML_BARE_KEY.match(key):
        return key
    return json.dumps(key, ensure_ascii=False)


def _toml_value(value: Any, key: str) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)) and all(
        isinstance(item, (str, int, float, bool)) for item in value
    ):
        return "[" + ", ".join(_toml_value(item, key) for item in value) + "]"
    raise ConfigurationError(
        f"Unsupported config value for {key!r}: {type(value).__name__}"
    )


def dumps_toml(
    config: Mapping[str, Any], *, config_version: int = CONFIG_VERSION
) -> str:
    """Serialize a flat configuration mapping as TOML."""

    lines = [
        f"# OpenAudio configuration (TOML schema version {config_version})",
        f"{CONFIG_VERSION_KEY} = {config_version}",
        "",
    ]
    for key in sorted(config):
        if key == CONFIG_VERSION_KEY:
            continue
        value = config[key]
        if value is None:
            continue
        lines.append(f"{_toml_key(str(key))} = {_toml_value(value, str(key))}")
    return "\n".join(lines) + "\n"


def _tomllib() -> Any:
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10
        import tomli as tomllib
    return tomllib


def loads_toml(text: str) -> dict[str, Any]:
    """Parse TOML text into a dictionary, raising ConfigurationError on failure."""

    try:
        data = _tomllib().loads(text)
    except Exception as exc:
        raise ConfigurationError(f"Invalid TOML configuration: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigurationError("TOML configuration must be a table of settings")
    version = data.pop(CONFIG_VERSION_KEY, None)
    if version is not None and (
        isinstance(version, bool) or version != CONFIG_VERSION
    ):
        raise ConfigurationError(
            f"Unsupported configuration schema version {version!r} "
            f"(supported: {CONFIG_VERSION})"
        )
    return data


def dumps_json(config: Mapping[str, Any]) -> str:
    return json.dumps(dict(config), indent=2)


def loads_json(text: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"Invalid JSON configuration: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigurationError("JSON configuration must be an object")
    return data
