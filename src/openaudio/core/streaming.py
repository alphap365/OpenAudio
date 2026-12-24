from __future__ import annotations

import importlib
import logging
import math
import os
import time
from pathlib import Path
from typing import Any, ClassVar

import yt_dlp

from openaudio.core.matcher import AudioMatcher
from openaudio.core.ytdlp_utils import cookie_options
from openaudio.domain.models import TrackMetadata
from openaudio.download.downloader import AudioDownloader, is_candidate_fatal_error
from openaudio.infrastructure.cache import make_cache_key
from openaudio.providers.cache import STREAM_URL_TTL, get_provider_cache
from openaudio.providers.youtube import YouTubeExtractor

logger = logging.getLogger(__name__)
_VLC_DLL_HANDLES: list[Any] = []
_VLC_DLL_PATHS: set[str] = set()


def _stream_cache_key(candidate_url: str, cookie_file: Any = None) -> str | None:
    video_id = YouTubeExtractor.parse_video_id(candidate_url)
    if not video_id:
        return None
    credential_mode = "cookie" if cookie_file else "anonymous"
    return make_cache_key("stream", "youtube", credential_mode, video_id)


def _stream_cache_lookup(key: str | None) -> tuple[str, dict[str, str]] | None:
    if not key:
        return None
    try:
        cached = get_provider_cache().get(key)
    except Exception:
        return None
    if not isinstance(cached, dict):
        return None
    stream_url = cached.get("url")
    if not isinstance(stream_url, str) or not stream_url:
        return None
    raw_headers = cached.get("headers")
    headers = (
        {str(name): str(value) for name, value in raw_headers.items()}
        if isinstance(raw_headers, dict)
        else {}
    )
    return stream_url, headers


def _stream_cache_store(
    key: str | None, stream_url: str, headers: dict[str, str]
) -> None:
    if not key:
        return
    try:
        get_provider_cache().set(
            key, {"url": stream_url, "headers": dict(headers)}, ttl=STREAM_URL_TTL
        )
    except Exception:
        logger.debug("Could not cache resolved stream URL", exc_info=True)


def _stream_cache_invalidate(key: str | None) -> None:
    if not key:
        return
    try:
        get_provider_cache().delete(key)
    except Exception:
        logger.debug("Could not invalidate stream URL cache", exc_info=True)


def clear_stream_cache() -> int:
    """Remove all cached stream URLs from the provider cache."""

    try:
        return get_provider_cache().invalidate("stream:youtube:")
    except Exception:
        return 0


class _CandidateStreamError(RuntimeError):
    def __init__(self, error: BaseException | None, fatal: bool) -> None:
        super().__init__(str(error))
        self.last_error = error
        self.fatal = fatal


class AudioStreamer:
    YDL_OPTS: ClassVar[dict[str, Any]] = {
        "format": "bestaudio/best",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "geo_bypass": True,
    }

    @classmethod
    def resolve_stream(
        cls, track: TrackMetadata, cookie_file: Any = None
    ) -> tuple[str, dict[str, str]]:
        if track.source_provider in ("bandcamp", "soundcloud") and track.source_url:
            candidates = [(track.source_url, 100.0)]
        elif cookie_file:
            candidates = AudioMatcher.get_ranked_candidates(
                track, cookie_file=cookie_file
            )
        else:
            candidates = AudioMatcher.get_ranked_candidates(track)
        if not candidates:
            raise RuntimeError(
                f"No audio candidates found for '{track.artist_str} - {track.title}'"
            )

        last_error = None
        candidate_list = list(candidates)
        attempted_urls: set[str] = set()
        tried_ids: set[str] = set()
        fallback_expanded = False
        candidate_index = 0

        def add_fallback_candidates() -> None:
            nonlocal fallback_expanded
            if fallback_expanded:
                return
            fallback_expanded = True
            try:
                if cookie_file:
                    fallback = AudioMatcher.get_fallback_candidates(
                        track, exclude_ids=tried_ids, cookie_file=cookie_file
                    )
                else:
                    fallback = AudioMatcher.get_fallback_candidates(
                        track, exclude_ids=tried_ids
                    )
            except Exception:
                logger.debug(
                    "Fallback stream candidate search failed for %s",
                    track.title,
                    exc_info=True,
                )
                return
            existing = {url for url, _ in candidate_list}
            for fallback_url, fallback_score in fallback:
                if fallback_url not in attempted_urls and fallback_url not in existing:
                    candidate_list.append((fallback_url, fallback_score))
                    existing.add(fallback_url)

        while len(attempted_urls) < 8:
            if candidate_index >= len(candidate_list):
                if not fallback_expanded and attempted_urls:
                    add_fallback_candidates()
                    if candidate_index < len(candidate_list):
                        continue
                break

            candidate_url, _score = candidate_list[candidate_index]
            candidate_index += 1
            if candidate_url in attempted_urls:
                continue
            attempted_urls.add(candidate_url)
            candidate_id = YouTubeExtractor.parse_video_id(candidate_url)
            if candidate_id:
                tried_ids.add(candidate_id)
            try:
                return cls.resolve_candidate(candidate_url, cookie_file=cookie_file)
            except _CandidateStreamError as exc:
                last_error = exc.last_error
                fatal_error = exc.fatal
            if fatal_error:
                add_fallback_candidates()

        raise RuntimeError(
            f"Could not resolve a playable audio stream for '{track.title}': "
            f"{last_error}"
        ) from last_error

    @classmethod
    def resolve_candidate(
        cls, candidate_url: str, cookie_file: Any = None
    ) -> tuple[str, dict[str, str]]:
        """Resolve a single candidate URL into a direct stream URL.

        Successful resolutions are cached by video id with a TTL and reused by
        stream prefetch; failures invalidate any stale cached entry.
        """

        cache_key = _stream_cache_key(candidate_url, cookie_file)
        cached = _stream_cache_lookup(cache_key)
        if cached is not None:
            return cached

        last_error: BaseException | None = None
        fatal_error = False
        for client_profile in AudioDownloader.CLIENT_PROFILES:
            ydl_opts = {
                **cls.YDL_OPTS,
                "extractor_args": {"youtube": {"player_client": client_profile}},
                **cookie_options(cookie_file),
            }
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(candidate_url, download=False)
                if not info or not info.get("url"):
                    raise RuntimeError("yt-dlp did not return a playable audio URL")

                stream_url = str(info["url"])
                if not stream_url.startswith(("http://", "https://")):
                    raise RuntimeError("yt-dlp returned an unsupported audio URL")

                headers = {
                    str(name).lower(): str(value)
                    for name, value in (info.get("http_headers") or {}).items()
                }
                _stream_cache_store(cache_key, stream_url, headers)
                return stream_url, headers
            except Exception as exc:
                last_error = exc
                fatal_error = is_candidate_fatal_error(exc)
                logger.debug(
                    "Could not resolve stream candidate %s with player "
                    "client profile %s",
                    candidate_url,
                    client_profile,
                    exc_info=True,
                )
                if fatal_error:
                    break
        _stream_cache_invalidate(cache_key)
        raise _CandidateStreamError(last_error, fatal_error)

    @classmethod
    def open_session(
        cls, track: TrackMetadata, cookie_file: Any = None
    ) -> VLCStreamSession:
        vlc = cls._load_vlc()
        stream_url, headers = (
            cls.resolve_stream(track, cookie_file=cookie_file)
            if cookie_file
            else cls.resolve_stream(track)
        )

        try:
            instance = vlc.Instance("--no-video")
        except Exception as exc:
            raise RuntimeError(
                "LibVLC could not be started. Install the VLC desktop/runtime "
                "for this platform and ensure its native libraries are available."
            ) from exc
        if instance is None:
            raise RuntimeError(
                "LibVLC could not be started. Install the VLC desktop/runtime "
                "for this platform and ensure its native libraries are available."
            )

        player = None
        media = None
        try:
            player = instance.media_player_new()
            media = instance.media_new(stream_url)
            user_agent = headers.get("user-agent")
            referer = headers.get("referer")
            if user_agent:
                media.add_option(f":http-user-agent={user_agent}")
            if referer:
                media.add_option(f":http-referrer={referer}")
            player.set_media(media)
            return VLCStreamSession(vlc, instance, player, media)
        except Exception:
            if media is not None:
                media.release()
            if player is not None:
                player.release()
            instance.release()
            raise

    @classmethod
    def open_local_session(cls, path: Path) -> VLCStreamSession:
        """Open a local audio file in a fresh VLC session."""
        vlc = cls._load_vlc()
        try:
            instance = vlc.Instance("--no-video")
        except Exception as exc:
            raise RuntimeError(
                "LibVLC could not be started. Install the VLC desktop/runtime "
                "for this platform and ensure its native libraries are available."
            ) from exc
        if instance is None:
            raise RuntimeError(
                "LibVLC could not be started. Install the VLC desktop/runtime "
                "for this platform and ensure its native libraries are available."
            )
        player = None
        media = None
        try:
            player = instance.media_player_new()
            # A proper file URI keeps paths containing '#', '?' or
            # non-ASCII characters intact (a bare path is parsed as an
            # MRL, where '#' starts a fragment).
            resolved_path = Path(path).expanduser().resolve()
            media_new_location = getattr(instance, "media_new_location", None)
            if callable(media_new_location):
                media = media_new_location(resolved_path.as_uri())
            else:
                media = instance.media_new(str(resolved_path))
            player.set_media(media)
            return VLCStreamSession(vlc, instance, player, media)
        except Exception:
            if media is not None:
                media.release()
            if player is not None:
                player.release()
            instance.release()
            raise

    @classmethod
    def play_track(cls, track: TrackMetadata, cookie_file: Any = None) -> None:
        session = (
            cls.open_session(track, cookie_file=cookie_file)
            if cookie_file
            else cls.open_session(track)
        )
        try:
            session.play()

            while True:
                state = session.state
                if state == session.vlc.State.Ended:
                    break
                if state == session.vlc.State.Error:
                    raise RuntimeError("VLC reported an audio playback error")
                if state == session.vlc.State.Stopped:
                    raise RuntimeError("VLC stopped before audio playback finished")
                time.sleep(0.2)
        except KeyboardInterrupt:
            return
        finally:
            try:
                session.close()
            except Exception:
                logger.warning("Could not close VLC session", exc_info=True)

    @staticmethod
    def _load_vlc():
        if os.name == "nt":
            AudioStreamer._prepare_windows_vlc()
        try:
            return importlib.import_module("vlc")
        except (ImportError, OSError, NotImplementedError) as exc:
            raise RuntimeError(
                "The python-vlc binding or native LibVLC library is unavailable. "
                "Install VLC for your operating system and make sure LibVLC is "
                "discoverable by OpenAudio."
            ) from exc

    @staticmethod
    def _prepare_windows_vlc() -> None:
        roots = [
            os.environ.get("VLC_PATH"),
            os.environ.get("ProgramFiles"),  # noqa: SIM112 - Windows env casing
            os.environ.get("ProgramFiles(x86)"),  # noqa: SIM112 - Windows env casing
            os.environ.get("LOCALAPPDATA"),
        ]
        paths = []
        if roots[0]:
            paths.append(Path(roots[0]))
        for root in roots[1:]:
            if root:
                paths.append(Path(root) / "VideoLAN" / "VLC")
                paths.append(Path(root) / "Programs" / "VideoLAN" / "VLC")

        seen = set()
        for path in paths:
            normalized = str(path.resolve()).casefold()
            if normalized in seen or normalized in _VLC_DLL_PATHS:
                continue
            seen.add(normalized)
            if (path / "libvlc.dll").is_file():
                add_dll_directory = getattr(os, "add_dll_directory", None)
                if add_dll_directory is None:
                    raise RuntimeError(
                        "This Windows Python runtime does not support adding "
                        "DLL search directories."
                    )
                _VLC_DLL_HANDLES.append(add_dll_directory(str(path)))
                _VLC_DLL_PATHS.add(normalized)
                plugin_path = path / "plugins"
                if plugin_path.is_dir():
                    os.environ.setdefault("VLC_PLUGIN_PATH", str(plugin_path))
                return


class VLCStreamSession:
    def __init__(self, vlc: Any, instance: Any, player: Any, media: Any) -> None:
        self.vlc = vlc
        self.instance = instance
        self.player = player
        self.media = media
        self._closed = False

    @property
    def state(self):
        return self.player.get_state()

    @property
    def current_time_ms(self) -> int:
        return max(0, int(self.player.get_time()))

    @property
    def duration_ms(self) -> int:
        return max(0, int(self.player.get_length()))

    def play(self, start_at_seconds: float = 0) -> None:
        if not math.isfinite(start_at_seconds) or start_at_seconds < 0:
            raise ValueError("Start time must be a non-negative number of seconds")
        if self.player.play() == -1:
            raise RuntimeError("VLC could not start audio playback")

        if start_at_seconds:
            self.wait_until_playing()
            self.seek_to(start_at_seconds)

    def wait_until_playing(self, timeout_seconds: float = 15) -> None:
        deadline = time.monotonic() + timeout_seconds
        while self.state != self.vlc.State.Playing:
            if self.state in (self.vlc.State.Error, self.vlc.State.Ended):
                raise RuntimeError("VLC could not start audio playback")
            if time.monotonic() >= deadline:
                raise RuntimeError("VLC did not become ready for playback")
            time.sleep(0.1)

    def pause(self) -> None:
        self.player.set_pause(1)

    def resume(self) -> None:
        self.player.set_pause(0)

    def seek_to(self, seconds: float) -> None:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Seek time must be a non-negative number of seconds")
        if not self.player.is_seekable():
            raise RuntimeError("This audio stream does not support seeking")

        target_ms = int(seconds * 1000)
        duration_ms = self.duration_ms
        if duration_ms and target_ms > duration_ms:
            raise ValueError("Seek time is beyond the end of the track")
        if self.player.set_time(target_ms) == -1:
            raise RuntimeError("VLC could not seek to that position")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.player.stop()
        finally:
            try:
                self.media.release()
            finally:
                try:
                    self.player.release()
                finally:
                    self.instance.release()
