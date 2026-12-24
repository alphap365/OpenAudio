"""Platform-aware configuration, data, cache, and log locations.

The 1.1.x line keeps the legacy ``~/.config/openaudio`` JSON config canonical.
These helpers add the platform-native directories that 1.2.0/2.0.0 will migrate
to, while environment overrides make them testable and scriptable today.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "openaudio"


def _env_path(name: str) -> Path | None:
    value = os.environ.get(name, "").strip()
    return Path(value).expanduser() if value else None


def _platform_path(kind: str) -> Path:
    try:
        import platformdirs
    except ModuleNotFoundError:  # pragma: no cover - platformdirs is a dependency
        platformdirs = None

    if platformdirs is not None:
        if kind == "config":
            return Path(
                platformdirs.user_config_path(
                    APP_NAME, appauthor=False, roaming=True
                )
            )
        if kind == "data":
            return Path(platformdirs.user_data_path(APP_NAME, appauthor=False))
        if kind == "cache":
            return Path(platformdirs.user_cache_path(APP_NAME, appauthor=False))
        if kind == "log":
            return Path(platformdirs.user_log_path(APP_NAME, appauthor=False))

    home = Path.home()
    if os.name == "nt":  # pragma: no cover - Windows fallback
        if kind == "config":
            base = Path(os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
        elif kind in {"cache", "log"}:
            base = Path(os.environ.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
        else:
            base = Path(os.environ.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
        return base / APP_NAME
    if sys.platform == "darwin":  # pragma: no cover - macOS fallback
        if kind == "cache":
            return home / "Library" / "Caches" / APP_NAME
        if kind == "log":
            return home / "Library" / "Logs" / APP_NAME
        return home / "Library" / "Application Support" / APP_NAME
    if kind == "config":  # pragma: no cover - Linux fallback
        return Path(os.environ.get("XDG_CONFIG_HOME") or (home / ".config")) / APP_NAME
    if kind == "data":
        return (
            Path(os.environ.get("XDG_DATA_HOME") or (home / ".local" / "share"))
            / APP_NAME
        )
    if kind == "cache":
        return Path(os.environ.get("XDG_CACHE_HOME") or (home / ".cache")) / APP_NAME
    return (
        Path(os.environ.get("XDG_STATE_HOME") or (home / ".local" / "state"))
        / APP_NAME
    )


def legacy_config_dir() -> Path:
    """The 1.1.6-and-earlier config directory (XDG-style on every OS)."""

    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else Path.home() / ".config"
    return base / APP_NAME


def legacy_config_file() -> Path:
    return legacy_config_dir() / "config.json"


def legacy_config_toml_file() -> Path:
    return legacy_config_dir() / "config.toml"


def config_dir() -> Path:
    override = _env_path("OPENAUDIO_CONFIG_DIR")
    return override if override is not None else _platform_path("config")


def config_file() -> Path:
    """The configured file path, honoring ``OPENAUDIO_CONFIG_FILE``."""

    override = _env_path("OPENAUDIO_CONFIG_FILE")
    return override if override is not None else config_dir() / "config.json"


def config_json_file() -> Path:
    path = config_file()
    return path if path.suffix.lower() == ".json" else path.with_suffix(".json")


def config_toml_file() -> Path:
    path = config_file()
    return path if path.suffix.lower() == ".toml" else path.with_suffix(".toml")


def data_dir() -> Path:
    override = _env_path("OPENAUDIO_DATA_DIR")
    return override if override is not None else _platform_path("data")


def cache_dir() -> Path:
    override = _env_path("OPENAUDIO_CACHE_DIR")
    return override if override is not None else _platform_path("cache")


def log_dir() -> Path:
    override = _env_path("OPENAUDIO_LOG_DIR")
    return override if override is not None else _platform_path("log")


def library_database_file() -> Path:
    """Preferred location for the library database once paths are migrated."""

    return data_dir() / "library.sqlite3"
