"""Persistent configuration with legacy JSON defaults and opt-in TOML."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from openaudio.config import paths, schema
from openaudio.config.migrate import backup_path, read_raw_config
from openaudio.core.models import DownloadOptions
from openaudio.utils.system import get_default_music_dir

ENV_PREFIX = schema.ENV_PREFIX


def _initial_config_dir() -> Path:
    override = os.environ.get("OPENAUDIO_CONFIG_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    # The legacy ``~/.config/openaudio`` location remains canonical in 1.1.x.
    return paths.legacy_config_dir()


def _initial_config_file() -> Path:
    override = os.environ.get("OPENAUDIO_CONFIG_FILE", "").strip()
    if override:
        return Path(override).expanduser()
    return CONFIG_DIR / "config.json"


CONFIG_DIR = _initial_config_dir()
CONFIG_FILE = _initial_config_file()

SUPPORTED_FORMATS = schema.SUPPORTED_FORMATS
SUPPORTED_SEARCH_SOURCES = schema.SUPPORTED_SEARCH_SOURCES
LEGACY_DEFAULT_NAMING_TEMPLATE = schema.LEGACY_DEFAULT_NAMING_TEMPLATE
CONFIG_VERSION = schema.CONFIG_VERSION
BOOLEAN_CONFIG_KEYS = schema.BOOLEAN_CONFIG_KEYS
DEFAULT_CONFIG: dict[str, Any] = dict(schema.DEFAULT_CONFIG)

# Backwards-compatible private coercion helpers.
_coerce_int = schema.coerce_int
_coerce_float = schema.coerce_float
_coerce_choice = schema.coerce_choice
_coerce_bool = schema.coerce_bool


def _normalize_config(data: dict[str, Any]) -> dict[str, Any]:
    return schema.normalize_config(data)


def _configured_format() -> str:
    return os.environ.get("OPENAUDIO_CONFIG_FORMAT", "").strip().lower()


def _sibling_toml(path: Path) -> Path:
    return path if path.suffix.lower() == ".toml" else path.with_suffix(".toml")


def _active_config_path() -> Path:
    """Select the JSON or opt-in TOML config file for the current run."""

    config_format = _configured_format()
    if CONFIG_FILE.suffix.lower() == ".toml":
        return CONFIG_FILE
    if config_format == "toml":
        return _sibling_toml(CONFIG_FILE)
    if config_format == "json":
        return CONFIG_FILE
    sibling_toml = _sibling_toml(CONFIG_FILE)
    if not CONFIG_FILE.exists() and sibling_toml.is_file():
        return sibling_toml
    return CONFIG_FILE


def _apply_env_overrides(config: dict[str, Any]) -> dict[str, Any]:
    overrides = schema.env_config_overrides()
    if not overrides:
        return config
    merged = dict(config)
    merged.update(overrides)
    return schema.normalize_config(merged)


def load_config() -> dict[str, Any]:
    active_file = _active_config_path()
    if not active_file.exists():
        save_config(DEFAULT_CONFIG)
        return _apply_env_overrides(dict(DEFAULT_CONFIG))

    data = read_raw_config(active_file)
    if data is None:
        # A corrupt/truncated config must not silently lose user settings:
        # fall back to the last good backup written by save_config().
        data = read_raw_config(backup_path(active_file))
    if data is None:
        base = dict(DEFAULT_CONFIG)
    else:
        base = schema.normalize_config(data)
    return _apply_env_overrides(base)


def get_search_source() -> str:
    cfg = load_config()
    env_override = schema.env_config_overrides().get("search_source")
    value = env_override if env_override is not None else cfg.get("search_source")
    return schema.coerce_choice(value, "auto", SUPPORTED_SEARCH_SOURCES)


def _serialized_config(config: dict[str, Any], target: Path) -> tuple[str, str]:
    if target.suffix.lower() == ".toml":
        return schema.dumps_toml(dict(config)), "toml"
    return json.dumps(config, indent=2), "json"


def save_config(config: dict[str, Any]) -> Path | None:
    active_file = _active_config_path()
    serialized, target_format = _serialized_config(config, active_file)
    fallback_payload = (
        json.dumps(config, indent=2)
        if target_format != "json"
        else serialized
    )
    tmp_path = active_file.with_name(active_file.name + ".tmp")
    try:
        active_file.parent.mkdir(parents=True, exist_ok=True)
        if read_raw_config(active_file) is not None:
            # Back up only a parseable file: overwriting the last good
            # .bak with a corrupt primary defeats the recovery path.
            try:
                shutil.copy2(active_file, backup_path(active_file))
            except OSError:
                pass
        tmp_path.write_text(serialized, encoding="utf-8", newline="\n")
        os.replace(tmp_path, active_file)
        return active_file
    except OSError:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        local_cfg = Path.cwd() / "openaudio_config.json"
        try:
            local_cfg.write_text(fallback_payload, encoding="utf-8")
            return local_cfg
        except OSError:
            return None


def _optional_path(value: Any) -> Path | None:
    text = str(value or "").strip()
    return Path(text).expanduser() if text else None


def get_download_options(overrides: dict[str, Any] | None = None) -> DownloadOptions:
    cfg = _apply_env_overrides(dict(load_config()))
    if overrides:
        cfg.update({k: v for k, v in overrides.items() if v is not None})

    out_dir_raw = cfg.get("output_dir") or str(get_default_music_dir())
    out_dir = Path(str(out_dir_raw)).expanduser()

    fmt = str(cfg.get("format") or "mp3").lower().lstrip(".")
    if fmt not in SUPPORTED_FORMATS:
        fmt = "mp3"

    template = cfg.get("naming_template")
    if (
        not isinstance(template, str)
        or not template.strip()
        or template == LEGACY_DEFAULT_NAMING_TEMPLATE
    ):
        template = DEFAULT_CONFIG["naming_template"]

    def flag(key: str) -> bool:
        default = bool(DEFAULT_CONFIG.get(key, False))
        return schema.coerce_bool(cfg.get(key, default), default)

    return DownloadOptions(
        format=fmt,
        bitrate=str(cfg.get("bitrate") or "320k"),
        output_dir=out_dir,
        sequential_naming=flag("sequential_naming"),
        naming_template=template,
        fetch_lyrics=flag("fetch_lyrics"),
        save_lrc=flag("save_lrc"),
        embed_cover=flag("embed_cover"),
        overwrite=flag("overwrite"),
        fill_missing_metadata=flag("fill_missing_metadata"),
        max_retries=schema.coerce_int(
            cfg.get("max_retries", 3), 3, minimum=0, maximum=10
        ),
        rate_limit_delay=schema.coerce_float(
            cfg.get("rate_limit_delay", 1.2), 1.2, minimum=0.0
        ),
        mobile_mode=flag("mobile_mode"),
        concurrent_downloads=schema.coerce_int(
            cfg.get("concurrent_downloads", 3), 3, minimum=1, maximum=5
        ),
        cookie_file=_optional_path(cfg.get("cookie_file")),
        archive_file=_optional_path(cfg.get("archive_file")),
        save_m3u=flag("save_m3u"),
    )
