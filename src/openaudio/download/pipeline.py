import logging
import threading
from collections.abc import Callable
from pathlib import Path

import yt_dlp

from openaudio.core.enrichment import MetadataEnricher
from openaudio.core.matcher import AudioMatcher
from openaudio.core.ytdlp_utils import cookie_options
from openaudio.domain.models import (
    DownloadOptions,
    DownloadProgress,
    PlaylistInfo,
    TrackMetadata,
    TrackStatus,
)
from openaudio.download.archive import open_archive
from openaudio.download.downloader import (
    AudioDownloader,
    DownloadCancelled,
    is_candidate_fatal_error,
)
from openaudio.download.lyrics import LyricsFetcher
from openaudio.download.prefetch import CandidatePrefetcher
from openaudio.download.sequencer import FilenameCollisionCoordinator, Sequencer
from openaudio.download.tagger import AudioTagger
from openaudio.providers.sources import ExternalSourceResolver
from openaudio.providers.spotify import SpotifyExtractor
from openaudio.providers.youtube import YouTubeExtractor
from openaudio.providers.ytmusic import YTMusicResolver

logger = logging.getLogger(__name__)


class DownloadFailedError(RuntimeError):
    """Raised when every candidate audio source failed."""

    def __init__(
        self,
        message: str,
        attempts: list[tuple[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.attempts = attempts or []


class DownloadPipeline:
    MAX_CANDIDATE_ATTEMPTS = 8

    @classmethod
    def resolve_input(
        cls,
        query_or_url: str,
        spotify_client_id: str = "",
        spotify_client_secret: str = "",
        search_source: str = "auto",
        cookie_file: Path | str | None = None,
    ) -> PlaylistInfo:
        query = query_or_url.strip()

        if SpotifyExtractor.is_spotify_url(query):
            return SpotifyExtractor.get_metadata(
                query,
                client_id=spotify_client_id,
                client_secret=spotify_client_secret,
            )

        if YouTubeExtractor.is_youtube_url(query):
            if cookie_file:
                return YouTubeExtractor.get_metadata(query, cookie_file=cookie_file)
            return YouTubeExtractor.get_metadata(query)

        if ExternalSourceResolver.provider_for_url(query):
            return ExternalSourceResolver.resolve(query)

        if cookie_file:
            return cls._resolve_search_query(
                query, search_source=search_source, cookie_file=cookie_file
            )
        return cls._resolve_search_query(query, search_source=search_source)

    @classmethod
    def _resolve_search_query(
        cls,
        query: str,
        search_source: str = "auto",
        cookie_file: Path | str | None = None,
    ) -> PlaylistInfo:
        source = cls._normalize_search_source(search_source)
        last_error: Exception | None = None

        for label, search in cls._search_attempts(source, cookie_file=cookie_file):
            try:
                return search(query)
            except Exception as exc:
                last_error = exc
                logger.debug("%s search failed for %r", label, query, exc_info=True)

        raise ValueError(
            f"No search results found for query: '{query}'"
        ) from last_error

    @classmethod
    def search_tracks(
        cls,
        query: str,
        search_source: str = "auto",
        limit: int = 10,
        cookie_file: Path | str | None = None,
    ) -> PlaylistInfo:
        """Return several catalog results for the live search tab."""

        source = cls._normalize_search_source(search_source)
        last_error: Exception | None = None

        for label, search in cls._search_attempts(
            source, limit=limit, cookie_file=cookie_file
        ):
            try:
                return search(query)
            except Exception as exc:
                last_error = exc
                logger.debug("%s search failed for %r", label, query, exc_info=True)

        raise ValueError(
            f"No search results found for query: '{query}'"
        ) from last_error

    @staticmethod
    def _normalize_search_source(search_source: str) -> str:
        source = str(search_source or "auto").strip().lower()
        return source if source in ("auto", "spotify", "ytmusic") else "auto"

    @classmethod
    def _search_attempts(
        cls,
        source: str,
        limit: int | None = None,
        cookie_file: Path | str | None = None,
    ):
        def ytdlp(query: str) -> PlaylistInfo:
            if cookie_file:
                return cls._search_ytdlp_tracks(query, limit, cookie_file=cookie_file)
            return cls._search_ytdlp_tracks(query, limit)

        if source == "spotify":
            return [
                ("Spotify", lambda q: cls._search_spotify_tracks(q, limit)),
                ("yt-dlp", ytdlp),
            ]
        if source == "ytmusic":
            return [
                ("YTMusic", lambda q: cls._search_ytmusic_tracks(q, limit)),
                ("yt-dlp", ytdlp),
            ]
        return [
            ("YTMusic", lambda q: cls._search_ytmusic_tracks(q, limit)),
            ("Spotify", lambda q: cls._search_spotify_tracks(q, limit)),
            ("yt-dlp", ytdlp),
        ]

    @classmethod
    def _search_ytmusic_tracks(
        cls, query: str, limit: int | None = None
    ) -> PlaylistInfo:
        resolver = YTMusicResolver()
        if limit is None:
            return resolver.resolve_track(query)

        songs = resolver.search_songs(query, limit=limit)
        if not songs:
            raise ValueError(f"No YTMusic songs found for query: '{query}'")
        tracks = [
            YTMusicResolver.track_from_song(song, index, len(songs))
            for index, song in enumerate(songs, 1)
        ]
        first = tracks[0]
        return PlaylistInfo(
            title=query,
            author=first.artists[0] if first.artists else "Unknown Artist",
            cover_url=first.cover_url,
            tracks=tracks,
            source_url=first.youtube_url or query,
            source_type="ytmusic_search",
        )

    @classmethod
    def _search_spotify_tracks(
        cls, query: str, limit: int | None = None
    ) -> PlaylistInfo:
        if limit is None:
            return SpotifyExtractor.search_track(query)
        return SpotifyExtractor.search_tracks(query, limit=limit)

    @classmethod
    def _search_ytdlp_entries(
        cls,
        query: str,
        limit: int,
        cookie_file: Path | str | None = None,
    ) -> list[dict]:
        ydl_opts = {
            "extract_flat": True,
            "skip_download": True,
            "quiet": True,
            "no_warnings": True,
            "geo_bypass": True,
            "extractor_args": {
                "youtube": {
                    # Current yt-dlp processes clients left to right; keep web
                    # last so it is never the first player response requested.
                    "player_client": ["android_music", "android", "mweb", "web"],
                }
            },
        }
        if cookie_file:
            ydl_opts.update(cookie_options(cookie_file))
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            res = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
        if not res or "entries" not in res or not res["entries"]:
            raise ValueError(f"No search results found for query: '{query}'")
        return [entry for entry in res["entries"] if entry]

    @classmethod
    def _track_from_ytdlp_entry(
        cls, entry: dict, index: int, total: int, source_provider: str
    ) -> TrackMetadata:
        title = entry.get("title") or "Unknown"
        uploader = entry.get("uploader") or entry.get("channel") or "Unknown Artist"
        duration = entry.get("duration", 0) or 0
        thumb = entry.get("thumbnail")
        vid = entry.get("id")
        raw_url = entry.get("url") or ""
        if not raw_url.startswith("http") and vid:
            raw_url = f"https://www.youtube.com/watch?v={vid}"
        video_url = raw_url or (
            f"https://www.youtube.com/watch?v={vid}" if vid else None
        )

        artist = uploader
        song_title = title
        if " - " in title:
            parts = title.split(" - ", 1)
            artist = parts[0].strip()
            song_title = parts[1].strip()

        return TrackMetadata(
            title=song_title,
            artists=[artist],
            album="Single",
            album_artist=artist,
            duration_seconds=float(duration),
            track_number=index,
            total_tracks=total,
            cover_url=thumb,
            source_url=video_url,
            source_id=vid,
            source_provider=source_provider,
            youtube_id=vid,
            youtube_url=video_url,
        )

    @classmethod
    def _search_ytdlp_tracks(
        cls,
        query: str,
        limit: int | None = None,
        cookie_file: Path | str | None = None,
    ) -> PlaylistInfo:
        entries = cls._search_ytdlp_entries(query, limit or 1, cookie_file=cookie_file)
        tracks = [
            cls._track_from_ytdlp_entry(
                entry,
                index,
                len(entries),
                "search" if limit is None else "youtube",
            )
            for index, entry in enumerate(entries, 1)
        ]
        first = tracks[0]
        return PlaylistInfo(
            title=first.title,
            author=first.primary_artist,
            cover_url=first.cover_url,
            tracks=tracks if limit is not None else tracks[:1],
            source_url=first.youtube_url or query,
            source_type="search",
        )

    @classmethod
    def process_track(
        cls,
        track: TrackMetadata,
        options: DownloadOptions,
        folder_name: str = "",
        total_tracks: int = 1,
        index: int = 1,
        progress_callback: Callable[[DownloadProgress], None] | None = None,
        collision_coordinator: FilenameCollisionCoordinator | None = None,
        collision_prompt: Callable[[Path, bool], str] | None = None,
        prefetcher: CandidatePrefetcher | None = None,
    ) -> Path:
        if options.cancel_event is not None and options.cancel_event.is_set():
            raise DownloadCancelled("Download cancelled by user")
        # A pending row chosen from a multi-result search is downloaded on its
        # own, so its album position from the result list must not leak into the
        # file tags as e.g. "3/10".
        if total_tracks == 1:
            track.total_tracks = 1
            track.track_number = 1

        MetadataEnricher.enrich(
            track,
            enabled=getattr(options, "fill_missing_metadata", True),
            deep=total_tracks <= 1,
        )

        dest_path = Sequencer.get_destination_path(
            track,
            options,
            folder_name=folder_name,
            total_tracks=total_tracks,
            index=index,
        )

        if options.archive_file is not None and open_archive(
            options.archive_file
        ).contains(track):
            if progress_callback:
                progress_callback(
                    DownloadProgress(
                        current_track_idx=index,
                        total_tracks=total_tracks,
                        track_title=track.title,
                        status=TrackStatus.SKIPPED,
                        download_percent=100.0,
                        output_path=dest_path,
                    )
                )
            return dest_path

        if collision_coordinator:
            if collision_prompt is None:
                raise ValueError("A collision prompt is required with a coordinator")
            reserved_path = collision_coordinator.reserve(
                dest_path, options.overwrite, collision_prompt
            )
            if reserved_path is None:
                if progress_callback:
                    progress_callback(
                        DownloadProgress(
                            current_track_idx=index,
                            total_tracks=total_tracks,
                            track_title=track.title,
                            status=TrackStatus.SKIPPED,
                            download_percent=100.0,
                            output_path=dest_path,
                        )
                    )
                return dest_path
            dest_path = reserved_path
        elif (
            dest_path.exists()
            and not options.overwrite
            and dest_path.stat().st_size >= AudioDownloader.MIN_VALID_FILE_SIZE
        ):
            if progress_callback:
                progress_callback(
                    DownloadProgress(
                        current_track_idx=index,
                        total_tracks=total_tracks,
                        track_title=track.title,
                        status=TrackStatus.SKIPPED,
                        download_percent=100.0,
                        output_path=dest_path,
                    )
                )
            return dest_path

        preexisting_dest = dest_path.exists()
        succeeded = False
        try:
            result = cls._process_track_to_destination(
                track,
                options,
                dest_path,
                preexisting_dest,
                total_tracks,
                index,
                progress_callback,
                prefetcher=prefetcher,
            )
            succeeded = True
            if options.archive_file is not None:
                open_archive(options.archive_file).add(track)
            return result
        finally:
            if collision_coordinator:
                collision_coordinator.release(
                    dest_path, discard_reservation=not succeeded
                )

    @classmethod
    def _process_track_to_destination(
        cls,
        track: TrackMetadata,
        options: DownloadOptions,
        dest_path: Path,
        preexisting_dest: bool,
        total_tracks: int,
        index: int,
        progress_callback: Callable[[DownloadProgress], None] | None,
        prefetcher: CandidatePrefetcher | None = None,
    ) -> Path:
        # A failed overwrite must not delete a complete file that was already on disk.

        if progress_callback:
            progress_callback(
                DownloadProgress(
                    current_track_idx=index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.MATCHING,
                )
            )

        def wrapped_callback(p: DownloadProgress):
            if p.current_track_idx == 0:
                p.current_track_idx = index
            if p.total_tracks == 0:
                p.total_tracks = total_tracks
            if progress_callback:
                progress_callback(p)

        if track.source_provider in ("bandcamp", "soundcloud") and track.source_url:
            candidates = [(track.source_url, 100.0)]
        elif options.cookie_file:
            candidates = AudioMatcher.get_ranked_candidates(
                track, cookie_file=options.cookie_file
            )
        else:
            candidates = AudioMatcher.get_ranked_candidates(track)
        if not candidates:
            raise RuntimeError(
                f"No audio candidates found on YouTube for '{track.artist_str} - {track.title}'"
            )

        # Lyrics are an independent network lookup. Start them now that the
        # metadata is fully resolved, so the request overlaps the audio download
        # instead of adding its full latency afterwards.
        lyrics_holder: dict[str, tuple] = {}
        lyrics_thread: threading.Thread | None = None
        if options.fetch_lyrics:

            def fetch_lyrics() -> None:
                lyrics_holder["value"] = LyricsFetcher.fetch_lyrics(track)

            lyrics_thread = threading.Thread(
                target=fetch_lyrics,
                name="openaudio-lyrics",
                daemon=True,
            )
            lyrics_thread.start()

        download_succeeded = False
        last_error = None
        attempts: list[tuple[str, str]] = []
        tried_ids: set[str] = set()
        attempted_urls: set[str] = set()
        candidate_list: list[tuple[str, float]] = list(candidates)
        fallback_expanded = False
        candidate_index = 0
        owns_prefetcher = False
        if prefetcher is None and bool(getattr(options, "prefetch_candidates", False)):
            prefetcher = CandidatePrefetcher(
                max_pending=2,
                cancel_event=options.cancel_event,
                pause_event=options.pause_event,
            )
            owns_prefetcher = True

        def add_fallback_candidates() -> None:
            nonlocal fallback_expanded
            if fallback_expanded:
                return
            fallback_expanded = True
            try:
                if options.cookie_file:
                    fallback = AudioMatcher.get_fallback_candidates(
                        track,
                        exclude_ids=tried_ids,
                        cookie_file=options.cookie_file,
                    )
                else:
                    fallback = AudioMatcher.get_fallback_candidates(
                        track, exclude_ids=tried_ids
                    )
            except Exception:
                logger.debug(
                    "Fallback candidate search failed for %s - %s",
                    track.artist_str,
                    track.title,
                    exc_info=True,
                )
                return
            for fallback_url, fallback_score in fallback:
                if fallback_url not in attempted_urls and fallback_url not in {
                    url for url, _ in candidate_list
                }:
                    candidate_list.append((fallback_url, fallback_score))

        try:
            while len(attempted_urls) < cls.MAX_CANDIDATE_ATTEMPTS:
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
                if options.cancel_event is not None and options.cancel_event.is_set():
                    raise DownloadCancelled("Download cancelled by user")
                attempted_urls.add(candidate_url)
                if prefetcher is not None:
                    for future_url, _future_score in candidate_list[candidate_index:]:
                        if future_url in attempted_urls:
                            continue
                        if not prefetcher.submit(
                            future_url, cookie_file=options.cookie_file
                        ):
                            break
                candidate_id = YouTubeExtractor.parse_video_id(candidate_url)
                if candidate_id:
                    tried_ids.add(candidate_id)
                try:
                    AudioDownloader.download_audio(
                        track,
                        dest_path,
                        options,
                        stream_url=candidate_url,
                        progress_callback=wrapped_callback,
                        track_index=index,
                        total_tracks=total_tracks,
                    )
                    if (
                        dest_path.exists()
                        and dest_path.stat().st_size
                        >= AudioDownloader.MIN_VALID_FILE_SIZE
                    ):
                        track.youtube_url = candidate_url
                        track.youtube_id = candidate_id
                        download_succeeded = True
                        break
                except DownloadCancelled:
                    if not preexisting_dest and dest_path.exists():
                        dest_path.unlink(missing_ok=True)
                    raise
                except Exception as e:
                    last_error = e
                    attempts.append((candidate_url, str(e)))
                    if not preexisting_dest and dest_path.exists():
                        dest_path.unlink(missing_ok=True)
                    if is_candidate_fatal_error(e):
                        add_fallback_candidates()
                    continue
        finally:
            if owns_prefetcher and prefetcher is not None:
                prefetcher.close(wait=False)

        if (
            not download_succeeded
            or not dest_path.exists()
            or dest_path.stat().st_size < AudioDownloader.MIN_VALID_FILE_SIZE
        ):
            if not preexisting_dest and dest_path.exists():
                dest_path.unlink(missing_ok=True)
            if attempts:
                logger.warning(
                    "All %s download attempts failed for %s - %s: %s",
                    len(attempts),
                    track.artist_str,
                    track.title,
                    "; ".join(f"{url}: {error}" for url, error in attempts),
                )
            raise DownloadFailedError(
                f"Failed to download audio for '{track.title}': {last_error}",
                attempts=attempts,
            ) from last_error

        plain_lyrics = None
        if options.fetch_lyrics:
            if lyrics_thread is not None:
                # The fetch has had the whole matching/download window to finish.
                lyrics_thread.join(timeout=8)
            plain_lyrics, synced_lyrics = lyrics_holder.get("value", (None, None))
            if synced_lyrics and options.save_lrc:
                LyricsFetcher.save_lrc_file(synced_lyrics, dest_path)

        if progress_callback:
            progress_callback(
                DownloadProgress(
                    current_track_idx=index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.TAGGING,
                    download_percent=100.0,
                )
            )

        AudioTagger.tag_file(
            dest_path,
            track,
            lyrics=plain_lyrics,
            embed_cover=options.embed_cover,
        )

        if progress_callback:
            progress_callback(
                DownloadProgress(
                    current_track_idx=index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.COMPLETED,
                    download_percent=100.0,
                    output_path=dest_path,
                )
            )

        return dest_path
