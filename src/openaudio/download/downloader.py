import shutil
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

import yt_dlp

from openaudio.core.ytdlp_utils import cookie_options
from openaudio.domain.models import (
    DownloadOptions,
    DownloadProgress,
    TrackMetadata,
    TrackStatus,
)


class DownloadCancelled(RuntimeError):
    """Raised when a user cancels an active download."""


# Errors that are properties of the video/source itself. Retrying them with
# another YouTube player client only multiplies request time; the caller
# should move on to the next candidate instead.
_CANDIDATE_FATAL_HINTS = (
    "video unavailable",
    "video is not available",
    "this video is unavailable",
    "private video",
    "video is private",
    "video has been removed",
    "removed by the uploader",
    "account associated with this video has been terminated",
    "copyright",
    "not available in your country",
    "blocked it in your country",
    "blocked in your country",
    "geo restricted",
    "geo-restricted",
    "members-only",
    "members only",
    "join this channel",
    "protected by drm",
    "drm protected",
    "drm-protected",
    "http error 404",
    "http error 410",
    "unsupported url",
    "ffmpeg did not produce",
)


def is_candidate_fatal_error(error: object) -> bool:
    """Return True when another client/candidate lookup is the right fallback."""

    seen: set[int] = set()
    current: BaseException | None
    current = error if isinstance(error, BaseException) else RuntimeError(str(error))
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        message = str(current).casefold()
        if any(hint in message for hint in _CANDIDATE_FATAL_HINTS):
            return True
        current = current.__cause__ or current.__context__
    return False


class AudioDownloader:
    CLIENT_PROFILES: ClassVar[list[list[str]]] = [
        ["android_music", "android", "mweb"],
        ["android"],
        # Current yt-dlp processes player_client entries left to right. Never
        # put a webpage client ("web"/"web_safari") first: yt-dlp 2026.12.x
        # raises UnboundLocalError for `new_player_ytcfg` when it is first.
        ["android", "web"],
        # Newer clients needed for some recent uploads; yt-dlp skips clients it
        # does not know in older releases, so these remain safe fallbacks.
        ["visionos"],
        ["android_vr"],
    ]

    MIN_VALID_FILE_SIZE = 100_000
    FRAGMENT_CONCURRENCY = 4

    @classmethod
    def _reset_temp_dir(cls, temp_dir: Path) -> None:
        shutil.rmtree(temp_dir, ignore_errors=True)
        temp_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def download_audio(
        cls,
        track: TrackMetadata,
        dest_path: Path,
        options: DownloadOptions,
        stream_url: str | None = None,
        progress_callback: Callable[[DownloadProgress], None] | None = None,
        track_index: int = 1,
        total_tracks: int = 1,
    ) -> Path:
        url_to_download = stream_url or track.youtube_url
        if not url_to_download:
            raise ValueError(f"No stream URL attached to track: {track.title}")

        if (
            dest_path.exists()
            and not options.overwrite
            and dest_path.stat().st_size >= cls.MIN_VALID_FILE_SIZE
        ):
            if progress_callback:
                prog = DownloadProgress(
                    current_track_idx=track_index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.SKIPPED,
                    download_percent=100.0,
                    output_path=dest_path,
                )
                progress_callback(prog)
            return dest_path

        temp_dir = Path(tempfile.mkdtemp(prefix="openaudio_"))
        temp_out_template = str(temp_dir / "%(id)s.%(ext)s")

        fmt = options.format.lower()
        quality = str(options.bitrate or "").strip().lower()
        if quality.endswith("k"):
            quality = quality[:-1]

        if fmt in ("flac", "wav"):
            preferred_quality = "0"
        else:
            # "best", "lossless" and other aliases are not numeric bitrates;
            # fall back to each format's default instead of letting yt-dlp
            # drop -b:a.
            default_quality = {"mp3": "320", "opus": "160", "m4a": "256"}.get(
                fmt, "256"
            )
            preferred_quality = quality if quality.isdigit() else default_quality

        try:
            retries = max(1, int(options.max_retries))
        except (TypeError, ValueError):
            retries = 3

        def yt_hook(d: dict):
            wait_for_resume()
            if not progress_callback:
                return

            status = d.get("status")
            if status == "downloading":
                total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                speed = d.get("speed") or 0
                eta = d.get("eta") or 0

                percent = (downloaded / total_bytes * 100.0) if total_bytes > 0 else 0.0
                speed_str = f"{speed / (1024 * 1024):.1f} MiB/s" if speed else ""
                eta_str = f"{int(eta)}s" if eta else ""

                prog = DownloadProgress(
                    current_track_idx=track_index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.DOWNLOADING,
                    download_percent=percent,
                    speed_str=speed_str,
                    eta_str=eta_str,
                )
                progress_callback(prog)
            elif status == "finished":
                prog = DownloadProgress(
                    current_track_idx=track_index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.CONVERTING,
                    download_percent=100.0,
                )
                progress_callback(prog)

        last_err = None

        def wait_for_resume() -> None:
            while options.pause_event is not None and options.pause_event.is_set():
                if options.cancel_event is not None and options.cancel_event.is_set():
                    raise DownloadCancelled("Download cancelled by user")
                time.sleep(0.1)
            if options.cancel_event is not None and options.cancel_event.is_set():
                raise DownloadCancelled("Download cancelled by user")

        try:
            for profile_idx, client_profile in enumerate(cls.CLIENT_PROFILES, 1):
                wait_for_resume()

                cls._reset_temp_dir(temp_dir)

                ydl_opts = {
                    "format": "bestaudio/best",
                    "outtmpl": temp_out_template,
                    "noplaylist": True,
                    "geo_bypass": True,
                    "extractor_args": {
                        "youtube": {
                            "player_client": client_profile,
                        }
                    },
                    "postprocessors": [
                        {
                            "key": "FFmpegExtractAudio",
                            "preferredcodec": fmt,
                            "preferredquality": preferred_quality,
                        }
                    ],
                    "postprocessor_args": {
                        "ExtractAudio": [
                            "-id3v2_version",
                            "3",
                            "-write_xing",
                            "1",
                            "-map_metadata",
                            "-1",
                        ]
                    },
                    "quiet": True,
                    "no_warnings": True,
                    "progress_hooks": [yt_hook],
                    "retries": retries,
                    "fragment_retries": retries,
                    "concurrent_fragment_downloads": cls.FRAGMENT_CONCURRENCY,
                    "socket_timeout": 25,
                    **cookie_options(options.cookie_file),
                }

                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([url_to_download])

                    # A cancel requested during download or conversion must
                    # not move the finished file into the library.
                    wait_for_resume()

                    expected_files = sorted(temp_dir.glob(f"*.{fmt}"))
                    if not expected_files:
                        raise RuntimeError(
                            f"FFmpeg did not produce a .{fmt} audio file for '{track.title}'"
                        )

                    generated_file = max(expected_files, key=lambda p: p.stat().st_size)

                    if generated_file.stat().st_size < cls.MIN_VALID_FILE_SIZE:
                        raise RuntimeError(
                            f"Downloaded audio file is too small "
                            f"({generated_file.stat().st_size} bytes)"
                        )

                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(generated_file), str(dest_path))
                    return dest_path

                except DownloadCancelled:
                    raise
                except Exception as e:
                    last_err = e
                    if is_candidate_fatal_error(e):
                        break
                    # Only failed attempts back off; successful downloads return
                    # immediately now that concurrency controls request pacing.
                    if profile_idx < len(cls.CLIENT_PROFILES):
                        backoff = max(
                            0.5 * profile_idx, min(options.rate_limit_delay, 2.0)
                        )
                        time.sleep(backoff)
        finally:
            shutil.rmtree(str(temp_dir), ignore_errors=True)

        raise RuntimeError(
            f"Download failed for {url_to_download}: {last_err}"
        ) from last_err
