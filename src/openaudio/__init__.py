"""OpenAudio package root with lazy public exports."""

from __future__ import annotations

import sys as _sys
from importlib import import_module
from types import ModuleType as _ModuleType
from typing import Any

__version__ = "1.1.9"

_EXPORTS: dict[str, tuple[str, str]] = {
    "check_internet_connection": (
        ".utils.system",
        "check_internet_connection",
    ),
    "clean_artist_name": (".utils.formatting", "clean_artist_name"),
    "execute_download": (".ui.cli", "execute_download"),
    "format_bytes": (".utils.formatting", "format_bytes"),
    "format_duration": (".utils.formatting", "format_duration"),
    "get_default_music_dir": (".utils.system", "get_default_music_dir"),
    "get_download_options": (".core.config", "get_download_options"),
    "get_ffmpeg_install_instructions": (
        ".utils.system",
        "get_ffmpeg_install_instructions",
    ),
    "get_ffmpeg_path": (".utils.system", "get_ffmpeg_path"),
    "get_platform_name": (".utils.system", "get_platform_name"),
    "is_ffmpeg_available": (".utils.system", "is_ffmpeg_available"),
    "is_narrow_screen": (".utils.system", "is_narrow_screen"),
    "is_termux": (".utils.system", "is_termux"),
    "load_config": (".core.config", "load_config"),
    "normalize_quality": (".main", "normalize_quality"),
    "pad_number": (".utils.formatting", "pad_number"),
    "parse_args": (".main", "parse_args"),
    "run_diagnostics": (".ui.cli", "run_diagnostics"),
    "run_interactive_tui": (".ui.tui", "run_interactive_tui"),
    "sanitize_filename": (".utils.formatting", "sanitize_filename"),
    "save_config": (".core.config", "save_config"),
}

__all__ = [
    "__version__",
    "check_internet_connection",
    "clean_artist_name",
    "execute_download",
    "format_bytes",
    "format_duration",
    "get_default_music_dir",
    "get_download_options",
    "get_ffmpeg_install_instructions",
    "get_ffmpeg_path",
    "get_platform_name",
    "is_ffmpeg_available",
    "is_narrow_screen",
    "is_termux",
    "load_config",
    "main",
    "normalize_quality",
    "pad_number",
    "parse_args",
    "run_diagnostics",
    "run_interactive_tui",
    "sanitize_filename",
    "save_config",
]


def main() -> None:
    """Run the CLI entry point without importing it at package import time."""

    from .main import main as _main

    return _main()


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attribute = target
    value = getattr(import_module(module_name, __name__), attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


class _OpenAudioPackage(_ModuleType):
    """Keep the ``main`` callable export when ``openaudio.main`` is imported.

    The eager 1.1.6 package rebound ``main`` to the function after loading the
    submodule. Lazy loading otherwise lets import machinery replace it with
    the module object.
    """

    def __setattr__(self, name: str, value: Any) -> None:
        if (
            name == "main"
            and isinstance(value, _ModuleType)
            and callable(self.__dict__.get("main"))
        ):
            return
        super().__setattr__(name, value)


_sys.modules[__name__].__class__ = _OpenAudioPackage
