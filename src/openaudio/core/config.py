import json
import os
import shutil
from pathlib import Path
from typing import Any, Dict

from openaudio.core.models import DownloadOptions
from openaudio.utils.system import get_default_music_dir

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "openaudio"
CONFIG_FILE = CONFIG_DIR / "config.json"

SUPPORTED_FORMATS = ("mp3", "flac", "wav", "opus", "m4a")
SUPPORTED_SEARCH_SOURCES = ("auto", "spotify", "ytmusic")
LEGACY_DEFAULT_NAMING_TEMPLATE = "{index:03d} - {title} - {artist}"

DEFAULT_CONFIG: Dict[str, Any] = {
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

def _coerce_int(value: Any, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    if maximum is not None:
        result = min(maximum, result)
    return result

def _coerce_float(value: Any, default: float, minimum: float | None = None) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    return result

def _coerce_choice(value: Any, default: str, choices: tuple[str, ...]) -> str:
    text = str(value or "").strip().lower()
    return text if text in choices else default


def _coerce_bool(value: Any, default: bool) -> bool:
    if isinstance(value, str):
        text = value.strip().casefold()
        if not text:
            return default
        return text in {"1", "true", "yes", "on"}
    if value is None:
        return default
    return bool(value)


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


def _read_json_object(path: Path) -> Dict[str, Any] | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _normalize_config(data: Dict[str, Any]) -> Dict[str, Any]:
    config = dict(DEFAULT_CONFIG)
    config.update(data)
    for key in BOOLEAN_CONFIG_KEYS:
        default = bool(DEFAULT_CONFIG.get(key, False))
        config[key] = _coerce_bool(config.get(key, default), default)
    config["search_source"] = _coerce_choice(
        config.get("search_source"), "auto", SUPPORTED_SEARCH_SOURCES
    )
    for key in ("cookie_file", "archive_file"):
        value = config.get(key)
        config[key] = str(value).strip() if value else ""
    return config


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return dict(DEFAULT_CONFIG)

    data = _read_json_object(CONFIG_FILE)
    if data is None:
        # A corrupt/truncated config must not silently lose user settings:
        # fall back to the last good backup written by save_config().
        data = _read_json_object(CONFIG_FILE.with_suffix(".bak"))
    if data is None:
        return dict(DEFAULT_CONFIG)
    return _normalize_config(data)


def get_search_source() -> str:
    return _coerce_choice(
        load_config().get("search_source"), "auto", SUPPORTED_SEARCH_SOURCES
    )


def save_config(config: Dict[str, Any]) -> Path | None:
    serialized = json.dumps(config, indent=2)
    tmp_path = CONFIG_FILE.with_name(CONFIG_FILE.name + ".tmp")
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if _read_json_object(CONFIG_FILE) is not None:
            # Back up only a parseable file: overwriting the last good
            # .bak with a corrupt primary defeats the recovery path.
            try:
                shutil.copy2(CONFIG_FILE, CONFIG_FILE.with_suffix(".bak"))
            except OSError:
                pass
        tmp_path.write_text(serialized, encoding="utf-8")
        os.replace(tmp_path, CONFIG_FILE)
        return CONFIG_FILE
    except OSError:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        local_cfg = Path.cwd() / "openaudio_config.json"
        try:
            local_cfg.write_text(serialized, encoding="utf-8")
            return local_cfg
        except OSError:
            return None

def _optional_path(value: Any) -> Path | None:
    text = str(value or "").strip()
    return Path(text).expanduser() if text else None


def get_download_options(overrides: Dict[str, Any] | None = None) -> DownloadOptions:
    cfg = load_config()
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
        return _coerce_bool(cfg.get(key, default), default)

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
        max_retries=_coerce_int(cfg.get("max_retries", 3), 3, minimum=0, maximum=10),
        rate_limit_delay=_coerce_float(cfg.get("rate_limit_delay", 1.2), 1.2, minimum=0.0),
        mobile_mode=flag("mobile_mode"),
        concurrent_downloads=_coerce_int(
            cfg.get("concurrent_downloads", 3), 3, minimum=1, maximum=5
        ),
        cookie_file=_optional_path(cfg.get("cookie_file")),
        archive_file=_optional_path(cfg.get("archive_file")),
        save_m3u=flag("save_m3u"),
    )
