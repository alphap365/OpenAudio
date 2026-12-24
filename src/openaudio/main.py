from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from openaudio import __version__


# Thin lazy wrappers keep the historical module-level patch points used by
# tests and callers while avoiding UI/VLC/network imports at module import time.
def get_download_options(overrides: dict[str, Any] | None = None) -> Any:
    from openaudio.core.config import get_download_options as _impl

    return _impl(overrides)


def get_search_source() -> str:
    from openaudio.core.config import get_search_source as _impl

    return _impl()


def read_batch_inputs(batch_file: Path | str) -> list[str]:
    from openaudio.core.batch import read_batch_inputs as _impl

    return _impl(batch_file)


def is_termux() -> bool:
    from openaudio.utils.system import is_termux as _impl

    return _impl()


def is_narrow_screen(threshold: int = 70) -> bool:
    from openaudio.utils.system import is_narrow_screen as _impl

    return _impl(threshold)


def OpenAudioApp() -> Any:  # noqa: N802 - compatibility name
    from openaudio.ui.tui import OpenAudioApp as _impl

    return _impl()


def MobileTUI() -> Any:  # noqa: N802 - compatibility name
    from openaudio.ui.mobile import MobileTUI as _impl

    return _impl()


def DownloadUI(*args: Any, **kwargs: Any) -> Any:  # noqa: N802 - compatibility name
    from openaudio.ui.progress import DownloadUI as _impl

    return _impl(*args, **kwargs)


def execute_download(
    query_or_url: str,
    options: Any,
    is_batch: bool = False,
    mobile: bool = False,
    search_source: str = "",
) -> int:
    from openaudio.ui.cli import execute_download as _impl

    return _impl(
        query_or_url,
        options,
        is_batch=is_batch,
        mobile=mobile,
        search_source=search_source,
    )


def execute_stream(
    query_or_url: str,
    search_source: str = "",
    cookie_file: Path | str | None = None,
) -> int:
    from openaudio.ui.cli import execute_stream as _impl

    return _impl(
        query_or_url, search_source=search_source, cookie_file=cookie_file
    )


def run_diagnostics() -> None:
    from openaudio.ui.cli import run_diagnostics as _impl

    _impl()


def _configure_logging_from_env() -> None:
    if not (
        os.environ.get("OPENAUDIO_LOG_LEVEL", "").strip()
        or os.environ.get("OPENAUDIO_LOG_FILE", "").strip()
    ):
        return
    try:
        from openaudio.infrastructure.logging import (
            collect_secret_values,
            configure_from_env,
        )

        secrets: tuple[str, ...] = ()
        try:
            from openaudio.core.config import load_config

            secrets = collect_secret_values(load_config())
        except Exception:
            secrets = ()
        configure_from_env(secrets=secrets)
    except Exception:
        pass


def normalize_quality(q: str | None) -> str | None:
    if not q:
        return None
    q_low = q.lower().strip()
    if q_low in ("320", "320k"):
        return "320k"
    if q_low in ("256", "256k"):
        return "256k"
    if q_low in ("192", "192k"):
        return "192k"
    if q_low in ("128", "128k"):
        return "128k"
    if q_low in ("best", "lossless", "max"):
        return "best"
    return q

RESERVED_CLI_COMMANDS = {"setup", "update", "uninstall", "doctor", "help"}

COMMAND_HINTS = {
    "setup": "From a source checkout, use scripts/setup.sh or scripts\\setup.bat.",
    "update": "For a Python-only install, upgrade with `uv tool upgrade pyopenaudio` or `pip install --upgrade pyopenaudio`.",
    "uninstall": "For a Python-only install, remove it with `uv tool uninstall pyopenaudio` or `pip uninstall pyopenaudio`.",
}


def build_parser():
    parser = argparse.ArgumentParser(
        prog="openaudio",
        description="OpenAudio - High-Quality Cross-Platform Music Downloader for Spotify & YouTube",
    )

    parser.add_argument(
        "url_or_query",
        nargs="?",
        default=None,
        help="Spotify/YouTube URL (track, playlist, album, artist) or song search query",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["mp3", "flac", "wav", "opus", "m4a"],
        default=None,
        help="Target audio format (default: mp3)",
    )
    parser.add_argument(
        "-q",
        "--quality",
        "--bitrate",
        dest="bitrate",
        default=None,
        help="Audio quality / bitrate (e.g. 320k, 256k, 192k, 128k, best)",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="output_dir",
        default=None,
        help="Destination directory for downloaded music",
    )
    parser.add_argument(
        "-c",
        "--concurrency",
        "--multi",
        dest="concurrent_downloads",
        type=int,
        choices=[1, 2, 3, 4, 5],
        default=None,
        help="Number of concurrent downloads (1-5)",
    )
    parser.add_argument(
        "--no-lyrics",
        dest="fetch_lyrics",
        action="store_false",
        default=None,
        help="Disable lyrics fetching and embedding",
    )
    parser.add_argument(
        "--lrc",
        dest="save_lrc",
        action="store_true",
        default=None,
        help="Save synced lyrics as external .lrc file",
    )
    parser.add_argument(
        "--batch",
        type=str,
        default=None,
        help="Path to text file with one URL/query per line",
    )
    parser.add_argument(
        "--search",
        type=str,
        default=None,
        help="Search for a song and download the best match",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Play one track directly without downloading it (requires VLC/LibVLC)",
    )
    parser.add_argument(
        "--search-source",
        choices=["auto", "spotify", "ytmusic"],
        default=None,
        help="Catalog used for typed searches (default: auto)",
    )
    parser.add_argument(
        "--no-fill-metadata",
        dest="fill_missing_metadata",
        action="store_false",
        default=None,
        help="Do not fill missing album/year/cover metadata from Spotify",
    )
    parser.add_argument(
        "--cookie-file",
        type=str,
        default=None,
        help="Path to a Netscape cookies.txt file for yt-dlp (YouTube/YT Music)",
    )
    parser.add_argument(
        "--archive",
        type=str,
        default=None,
        help="Path to a text archive of downloaded tracks to skip on future runs",
    )
    parser.add_argument(
        "--m3u",
        dest="save_m3u",
        action="store_true",
        default=None,
        help="Save an .m3u8 playlist next to multi-track downloads",
    )
    parser.add_argument(
        "--mobile",
        "--simple",
        dest="mobile",
        action="store_true",
        default=False,
        help="Enable mobile / Termux compact simple UI mode",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        default=None,
        help="Force overwrite existing downloaded files",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        "--tui",
        dest="tui",
        action="store_true",
        help="Launch full-screen interactive Textual TUI app",
    )
    parser.add_argument(
        "--check",
        "--diagnostics",
        dest="diagnostics",
        action="store_true",
        help="Run system and FFmpeg diagnostics",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"OpenAudio {__version__}",
    )

    return parser


def parse_args():
    return build_parser().parse_args()


def handle_reserved_command(command: str) -> None:
    if command == "help":
        build_parser().print_help()
        sys.exit(0)
    if command == "doctor":
        run_diagnostics()
        sys.exit(0)

    print(
        f"OpenAudio: '{command}' is a package launcher command, not a song search query.\n"
        f"Run `openaudio {command}` through the Bun/npm package launcher (@alphap365/openaudio).\n"
        f"{COMMAND_HINTS[command]}\n"
        f'If you meant to download a song named "{command}", use `openaudio --search "{command}"`.',
        file=sys.stderr,
    )
    sys.exit(2)


def main():
    args = parse_args()
    _configure_logging_from_env()

    command = (args.url_or_query or "").strip().lower()
    if (
        command in RESERVED_CLI_COMMANDS
        and not args.search
        and not args.batch
        and not args.stream
    ):
        handle_reserved_command(command)

    if args.diagnostics:
        run_diagnostics()
        sys.exit(0)

    if args.stream:
        if args.batch:
            raise SystemExit("--stream cannot be combined with --batch")
        query_or_url = args.search or args.url_or_query
        if not query_or_url:
            raise SystemExit("--stream requires a song query or track URL")
        code = execute_stream(
            query_or_url,
            search_source=args.search_source or get_search_source(),
            cookie_file=args.cookie_file,
        )
        sys.exit(code)

    if args.tui or (not args.url_or_query and not args.batch and not args.search):
        if not sys.stdin.isatty():
            print("OpenAudio: No input URL provided. Use 'openaudio --help' for usage.")
            sys.exit(1)

        if args.mobile or (
            (is_termux() or is_narrow_screen()) and not args.tui
        ):
            mobile_tui = MobileTUI()
            mobile_tui.start()
            sys.exit(0)
        else:

            app = OpenAudioApp()
            app.run()
            sys.exit(0)

    bitrate = normalize_quality(args.bitrate)
    overrides = {
        "format": args.format,
        "bitrate": bitrate,
        "output_dir": args.output_dir,
        "fetch_lyrics": args.fetch_lyrics,
        "save_lrc": args.save_lrc,
        "overwrite": args.overwrite,
        "mobile_mode": True if (args.mobile or is_narrow_screen()) else None,
        "concurrent_downloads": args.concurrent_downloads,
        "fill_missing_metadata": args.fill_missing_metadata,
        "cookie_file": args.cookie_file,
        "archive_file": args.archive,
        "save_m3u": args.save_m3u,
    }
    options = get_download_options(overrides)
    search_source = args.search_source or get_search_source()

    if args.search:
        code = execute_download(
            args.search, options, mobile=args.mobile, search_source=search_source
        )
        sys.exit(code)

    if args.batch:
        bpath = Path(args.batch).expanduser()
        if not bpath.is_file():
            ui = DownloadUI()
            ui.display_error_popup("Batch File Not Found", f"Cannot open {bpath}")
            sys.exit(1)

        try:
            urls = read_batch_inputs(bpath)
        except ValueError as exc:
            ui = DownloadUI()
            ui.display_error_popup("Invalid Batch File", str(exc))
            sys.exit(1)

        exit_code = 0
        for u in urls:
            if (
                execute_download(
                    u,
                    options,
                    is_batch=True,
                    mobile=args.mobile,
                    search_source=search_source,
                )
                != 0
            ):
                exit_code = 1
        sys.exit(exit_code)

    if args.url_or_query:
        code = execute_download(
            args.url_or_query,
            options,
            mobile=args.mobile,
            search_source=search_source,
        )
        sys.exit(code)

if __name__ == "__main__":
    main()
