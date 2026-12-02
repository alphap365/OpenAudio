import json
import os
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
    "save_lrc": False,
    "embed_cover": True,
    "overwrite": False,
    "fill_missing_metadata": True,
    "search_source": "auto",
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


def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return dict(DEFAULT_CONFIG)

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            config = dict(DEFAULT_CONFIG)
            config.update(data)
            config["search_source"] = _coerce_choice(
                config.get("search_source"), "auto", SUPPORTED_SEARCH_SOURCES
            )
            return config
    except Exception:
        return dict(DEFAULT_CONFIG)


def get_search_source() -> str:
    return _coerce_choice(
        load_config().get("search_source"), "auto", SUPPORTED_SEARCH_SOURCES
    )


def save_config(config: Dict[str, Any]) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except Exception:
        local_cfg = Path.cwd() / "openaudio_config.json"
        try:
            with open(local_cfg, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2)
        except Exception:
            # Settings persistence must never crash the downloader or the UI.
            pass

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

    return DownloadOptions(
        format=fmt,
        bitrate=str(cfg.get("bitrate") or "320k"),
        output_dir=out_dir,
        sequential_naming=bool(cfg.get("sequential_naming", True)),
        naming_template=template,
        fetch_lyrics=bool(cfg.get("fetch_lyrics", True)),
        save_lrc=bool(cfg.get("save_lrc", False)),
        embed_cover=bool(cfg.get("embed_cover", True)),
        overwrite=bool(cfg.get("overwrite", False)),
        fill_missing_metadata=bool(cfg.get("fill_missing_metadata", True)),
        max_retries=_coerce_int(cfg.get("max_retries", 3), 3, minimum=0, maximum=10),
        rate_limit_delay=_coerce_float(cfg.get("rate_limit_delay", 1.2), 1.2, minimum=0.0),
        mobile_mode=bool(cfg.get("mobile_mode", False)),
        concurrent_downloads=_coerce_int(
            cfg.get("concurrent_downloads", 3), 3, minimum=1, maximum=5
        ),
    )
