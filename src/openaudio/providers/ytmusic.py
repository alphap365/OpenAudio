from __future__ import annotations

import threading
import urllib.parse
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, ClassVar

from rapidfuzz import fuzz

from openaudio.domain.models import Candidate, PlaylistInfo, TrackMetadata
from openaudio.providers.base import RequestContext
from openaudio.providers.cache import (
    SEARCH_TTL,
    cached_provider_value,
    playlist_from_dict,
    playlist_to_dict,
    provider_cache_key,
    run_blocking,
)

try:
    from ytmusicapi import YTMusic
except ImportError:  # Optional integration; legacy yt-dlp path remains available.
    YTMusic = None  # type: ignore[assignment,misc]


@dataclass(frozen=True)
class YTMusicSong:
    video_id: str
    title: str
    artists: list[str]
    album: str
    duration_seconds: float
    album_id: str | None = None
    video_type: str = ""
    views: int = 0
    thumbnail: str | None = None

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


@dataclass(frozen=True)
class YTMusicSource:
    video_id: str
    title: str
    artists: list[str]
    duration_seconds: float
    video_type: str = ""
    views: int = 0

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


class YTMusicResolver:
    """Music-native discovery and source resolution using ytmusicapi.

    This class deliberately does not download anything. It resolves recording
    metadata first, then discovers YouTube Music video sources for that
    recording. Callers can continue using the existing yt-dlp downloader.
    """

    CACHE_SIZE = 64

    _default_client: Any = None
    _default_client_lock = threading.Lock()
    _shared_cache: ClassVar[OrderedDict[tuple[str, str, int], tuple]] = OrderedDict()
    _shared_cache_lock = threading.RLock()

    def __init__(self, client: Any = None) -> None:
        self._instance_cache: OrderedDict[tuple[str, str, int], tuple] = OrderedDict()
        if client is not None:
            self.client = client
            self._uses_shared_cache = False
        elif YTMusic is not None:
            resolver_cls = type(self)
            with resolver_cls._default_client_lock:
                if resolver_cls._default_client is None:
                    resolver_cls._default_client = YTMusic()
                self.client = resolver_cls._default_client
            self._uses_shared_cache = True
        else:
            raise RuntimeError("ytmusicapi is not installed")

    @classmethod
    def reset(cls) -> None:
        """Drop the shared client and cached searches (mainly for tests)."""

        with cls._default_client_lock:
            cls._default_client = None
        with cls._shared_cache_lock:
            cls._shared_cache.clear()

    @staticmethod
    def _cache_key(kind: str, query: str, limit: int) -> tuple[str, str, int]:
        normalized = " ".join((query or "").split()).casefold()
        return (kind, normalized, int(limit))

    def _cache_get(self, key: tuple[str, str, int]) -> list[Any] | None:
        cache = self._shared_cache if self._uses_shared_cache else self._instance_cache
        lock = self._shared_cache_lock if self._uses_shared_cache else None
        if lock is not None:
            with lock:
                cached = cache.get(key)
                if cached is not None:
                    cache.move_to_end(key)
                return list(cached) if cached is not None else None
        cached = cache.get(key)
        if cached is not None:
            cache.move_to_end(key)
            return list(cached)
        return None

    def _cache_put(self, key: tuple[str, str, int], values: list[Any]) -> None:
        cache = self._shared_cache if self._uses_shared_cache else self._instance_cache
        lock = self._shared_cache_lock if self._uses_shared_cache else None

        def store() -> None:
            cache[key] = tuple(values)
            cache.move_to_end(key)
            while len(cache) > self.CACHE_SIZE:
                cache.popitem(last=False)

        if lock is not None:
            with lock:
                store()
        else:
            store()

    @staticmethod
    def _duration_seconds(value: Any) -> float:
        if isinstance(value, (int, float)):
            return float(value)
        if not value:
            return 0.0
        text = str(value).strip()
        parts = text.split(":")
        try:
            if len(parts) == 3:
                return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
            if len(parts) == 2:
                return float(parts[0]) * 60 + float(parts[1])
            return float(text)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _views(value: Any) -> int:
        """Parse ytmusicapi view counts, which are human-readable strings.

        The API returns values such as ``"3.7B"``, ``"51M"`` or ``"127K"``,
        so calling ``int()`` directly on the field raises ``ValueError``.
        """
        if isinstance(value, bool):
            return 0
        if isinstance(value, (int, float)):
            return int(value)
        if not value:
            return 0

        text = str(value).strip().upper().replace(",", "")
        multiplier = 1
        if text.endswith("B"):
            multiplier = 1_000_000_000
            text = text[:-1]
        elif text.endswith("M"):
            multiplier = 1_000_000
            text = text[:-1]
        elif text.endswith("K"):
            multiplier = 1_000
            text = text[:-1]

        try:
            return int(float(text) * multiplier)
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _artists(item: dict) -> list[str]:
        result: list[str] = []
        for artist in item.get("artists") or []:
            name = artist.get("name") if isinstance(artist, dict) else str(artist)
            if name and name not in result:
                result.append(name)
        if not result:
            artist = item.get("artist")
            if isinstance(artist, dict):
                artist = artist.get("name")
            if artist:
                result.append(str(artist))
        return result

    @staticmethod
    def _thumbnail(item: dict) -> str | None:
        thumbnails = item.get("thumbnails")
        if not isinstance(thumbnails, list):
            return None
        valid = [
            thumb
            for thumb in thumbnails
            if isinstance(thumb, dict) and thumb.get("url")
        ]
        if not valid:
            return None
        best = max(
            valid,
            key=lambda thumb: (thumb.get("width") or 0) * (thumb.get("height") or 0),
        )
        return best.get("url")

    @classmethod
    def _song_from_item(cls, item: dict) -> YTMusicSong | None:
        video_id = item.get("videoId")
        title = item.get("title")
        if not video_id or not title:
            return None
        album = item.get("album") or {}
        if isinstance(album, dict):
            album_name = album.get("name") or ""
            album_id = album.get("id")
        else:
            album_name = str(album)
            album_id = None
        return YTMusicSong(
            video_id=str(video_id),
            title=str(title),
            artists=cls._artists(item),
            album=str(album_name),
            duration_seconds=cls._duration_seconds(
                item.get("duration_seconds") or item.get("duration")
            ),
            album_id=album_id,
            video_type=str(item.get("videoType") or ""),
            views=cls._views(item.get("views")),
            thumbnail=(
                cls._thumbnail(item)
                or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
            ),
        )

    @classmethod
    def _source_from_item(cls, item: dict) -> YTMusicSource | None:
        video_id = item.get("videoId")
        title = item.get("title")
        if not video_id or not title:
            return None
        return YTMusicSource(
            video_id=str(video_id),
            title=str(title),
            artists=cls._artists(item),
            duration_seconds=cls._duration_seconds(
                item.get("duration_seconds") or item.get("duration")
            ),
            video_type=str(item.get("videoType") or ""),
            views=cls._views(item.get("views")),
        )

    @staticmethod
    def _query_text(track: TrackMetadata) -> str:
        return f"{track.primary_artist} {track.title}".strip()

    @classmethod
    def _identity_score(cls, track: TrackMetadata, song: YTMusicSong) -> float:
        title = fuzz.token_set_ratio(track.title, song.title)
        target_artists = [a.lower() for a in track.artists if a]
        result_artists = [a.lower() for a in song.artists if a]
        artist_score = 0.0
        if target_artists and result_artists:
            artist_score = max(
                fuzz.token_set_ratio(a, b)
                for a in target_artists
                for b in result_artists
            )

        duration_score = 0.0
        if track.duration_seconds > 0 and song.duration_seconds > 0:
            diff = abs(track.duration_seconds - song.duration_seconds)
            if diff <= 2:
                duration_score = 100.0
            elif diff <= 5:
                duration_score = 90.0
            elif diff <= 10:
                duration_score = 70.0
            elif diff <= 20:
                duration_score = 40.0
            else:
                duration_score = max(0.0, 40.0 - diff)

        return title * 0.55 + artist_score * 0.35 + duration_score * 0.10

    @classmethod
    def score_song(cls, track: TrackMetadata, song: YTMusicSong) -> float:
        """Return a 0-100 confidence score for a catalog song match."""
        return cls._identity_score(track, song)

    def search_songs(self, query: str, limit: int = 20) -> list[YTMusicSong]:
        key = self._cache_key("songs", query, limit)
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        results = self.client.search(query, filter="songs", limit=limit)
        songs: list[YTMusicSong] = []
        for item in results or []:
            song = self._song_from_item(item)
            if song:
                songs.append(song)
        songs = songs[:limit]
        self._cache_put(key, songs)
        return list(songs)

    def resolve_song(self, track: TrackMetadata, limit: int = 20) -> YTMusicSong:
        songs = self.search_songs(self._query_text(track), limit=limit)
        if not songs:
            raise RuntimeError(
                f"No YTMusic songs found for '{track.artist_str} - {track.title}'"
            )

        best = max(songs, key=lambda song: self._identity_score(track, song))
        return best

    @classmethod
    def track_from_song(
        cls, song: YTMusicSong, index: int = 1, total: int = 1
    ) -> TrackMetadata:
        artist = song.artists[0] if song.artists else "Unknown Artist"
        return TrackMetadata(
            title=song.title,
            artists=song.artists or [artist],
            album=song.album or "Single",
            album_artist=artist,
            duration_seconds=song.duration_seconds,
            track_number=index,
            total_tracks=total,
            cover_url=song.thumbnail,
            source_url=song.url,
            source_id=song.video_id,
            source_provider="ytmusic",
            youtube_id=song.video_id,
            youtube_url=song.url,
        )

    def resolve_track(self, query: str, limit: int = 20) -> PlaylistInfo:
        songs = self.search_songs(query, limit=limit)
        if not songs:
            raise ValueError(f"No YTMusic songs found for query: '{query}'")
        song = max(
            songs,
            key=lambda item: fuzz.token_set_ratio(
                query, f"{', '.join(item.artists)} {item.title}"
            ),
        )
        artist = song.artists[0] if song.artists else "Unknown Artist"
        track = self.track_from_song(song)
        return PlaylistInfo(
            title=song.title,
            author=artist,
            cover_url=song.thumbnail,
            tracks=[track],
            source_url=track.youtube_url or query,
            source_type="ytmusic",
        )

    def search_sources(
        self, track: TrackMetadata, limit: int = 20
    ) -> list[YTMusicSource]:
        query = self._query_text(track)
        key = self._cache_key("videos", query, limit)
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        results = self.client.search(query, filter="videos", limit=limit)
        sources: list[YTMusicSource] = []
        for item in results or []:
            source = self._source_from_item(item)
            if source:
                sources.append(source)
        sources = sources[:limit]
        self._cache_put(key, sources)
        return list(sources)

    @classmethod
    def source_score(cls, track: TrackMetadata, source: YTMusicSource) -> float:
        title_score = fuzz.token_set_ratio(track.title, source.title)
        artist_score = 0.0
        target_artists = [a for a in track.artists if a]
        source_artists = [a for a in source.artists if a]
        if target_artists and source_artists:
            artist_score = max(
                fuzz.token_set_ratio(a, b)
                for a in target_artists
                for b in source_artists
            )

        score = title_score * 0.55 + artist_score * 0.35
        if track.duration_seconds > 0 and source.duration_seconds > 0:
            diff = abs(track.duration_seconds - source.duration_seconds)
            if diff <= 3:
                score += 10
            elif diff <= 10:
                score += 5
            elif diff > 30:
                score -= 15

        if source.video_type == "MUSIC_VIDEO_TYPE_OMV":
            score += 5

        return max(0.0, min(100.0, score))

    def resolve_sources(
        self, track: TrackMetadata, limit: int = 20
    ) -> list[tuple[str, float]]:
        sources = self.search_sources(track, limit=limit)
        ranked = sorted(
            ((source.url, self.source_score(track, source)) for source in sources),
            key=lambda item: item[1],
            reverse=True,
        )
        return ranked

    async def search_songs_async(
        self,
        query: str,
        limit: int = 20,
        ctx: RequestContext | None = None,
    ) -> list[YTMusicSong]:
        return await run_blocking(self.search_songs, query, limit=limit, ctx=ctx)

    async def search_sources_async(
        self,
        track: TrackMetadata,
        limit: int = 20,
        ctx: RequestContext | None = None,
    ) -> list[YTMusicSource]:
        return await run_blocking(self.search_sources, track, limit=limit, ctx=ctx)

    async def resolve_song_async(
        self,
        track: TrackMetadata,
        limit: int = 20,
        ctx: RequestContext | None = None,
    ) -> YTMusicSong:
        return await run_blocking(self.resolve_song, track, limit=limit, ctx=ctx)

    async def resolve_sources_async(
        self,
        track: TrackMetadata,
        limit: int = 20,
        ctx: RequestContext | None = None,
    ) -> list[tuple[str, float]]:
        return await run_blocking(self.resolve_sources, track, limit=limit, ctx=ctx)


class YTMusicProvider:
    """Catalog and audio-source adapter around :class:`YTMusicResolver`."""

    name = "ytmusic"

    def __init__(self, resolver: Any = None) -> None:
        self._resolver = resolver

    @property
    def resolver(self) -> YTMusicResolver:
        if self._resolver is None:
            self._resolver = YTMusicResolver()
        return self._resolver

    def can_handle_url(self, url: str) -> bool:
        text = (url or "").strip()
        if text.startswith("ytmusic:"):
            return True
        try:
            host = (
                urllib.parse.urlparse(text if "://" in text else f"//{text}").hostname
                or ""
            )
        except ValueError:
            return False
        host = host.casefold().rstrip(".")
        return host == "music.youtube.com" or host.endswith(".music.youtube.com")

    async def resolve_url(
        self, url: str, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        key = provider_cache_key("resolve", self.name, url, ctx=ctx)

        async def load() -> dict:
            from openaudio.providers.youtube import YouTubeExtractor

            if YouTubeExtractor.parse_video_id(url):
                playlist = await run_blocking(
                    YouTubeExtractor.get_metadata, url, ctx=ctx
                )
            else:
                playlist = await run_blocking(self.resolver.resolve_track, url, ctx=ctx)
            return playlist_to_dict(playlist)

        data = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return playlist_from_dict(data)

    async def search(
        self, query: str, limit: int, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        key = provider_cache_key("search", self.name, query, int(limit), ctx=ctx)

        async def load() -> dict:
            songs = await self.resolver.search_songs_async(query, limit=limit, ctx=ctx)
            tracks = [
                YTMusicResolver.track_from_song(song, index=index, total=len(songs))
                for index, song in enumerate(songs, 1)
            ]
            first = songs[0] if songs else None
            playlist = PlaylistInfo(
                title=query,
                author=(first.artists[0] if first and first.artists else "Unknown"),
                cover_url=(first.thumbnail if first else None),
                tracks=tracks,
                source_url=(
                    first.url
                    if first
                    else f"https://music.youtube.com/search?q={urllib.parse.quote(query)}"
                ),
                source_type="ytmusic_search",
            )
            return playlist_to_dict(playlist)

        data = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return playlist_from_dict(data)

    async def find_candidates(
        self, track: TrackMetadata, ctx: RequestContext | None = None
    ) -> list[Candidate]:
        limit = 20
        if ctx is not None:
            try:
                limit = int(ctx.metadata.get("candidate_limit", 20))
            except (TypeError, ValueError):
                limit = 20
        ranked = await self.resolver.resolve_sources_async(track, limit=limit, ctx=ctx)
        candidates: list[Candidate] = []
        for url, score in ranked or []:
            raw_score = float(score or 0.0)
            confidence = raw_score / 100.0 if raw_score > 1.0 else raw_score
            candidates.append(
                Candidate(
                    url=str(url),
                    title=track.title,
                    provider=self.name,
                    duration_seconds=track.duration_seconds or None,
                    confidence=max(0.0, min(1.0, confidence)),
                )
            )
        return candidates


__all__ = [
    "YTMusicProvider",
    "YTMusicResolver",
    "YTMusicSong",
    "YTMusicSource",
]
