"""Metadata extraction for supported non-YouTube audio pages."""

from __future__ import annotations

from typing import ClassVar
from urllib.parse import urlparse

import yt_dlp

from openaudio.domain.models import (
    Candidate,
    PlaylistInfo,
    TrackMetadata,
    normalize_release_year,
)
from openaudio.providers.base import RequestContext
from openaudio.providers.cache import (
    SEARCH_TTL,
    cached_provider_value,
    playlist_from_dict,
    playlist_to_dict,
    provider_cache_key,
    run_blocking,
)


class ExternalSourceResolver:
    PROVIDER_DOMAINS: ClassVar[dict[str, tuple[str, ...]]] = {
        "bandcamp": ("bandcamp.com",),
        "soundcloud": ("soundcloud.com", "on.soundcloud.com"),
    }

    @classmethod
    def provider_for_url(cls, url: str) -> str | None:
        try:
            host = (urlparse(url).hostname or "").casefold().rstrip(".")
        except ValueError:
            return None
        for provider, domains in cls.PROVIDER_DOMAINS.items():
            if any(host == domain or host.endswith(f".{domain}") for domain in domains):
                return provider
        return None

    @classmethod
    def resolve(cls, url: str) -> PlaylistInfo:
        provider = cls.provider_for_url(url)
        if provider is None:
            raise ValueError(f"Unsupported audio source URL: {url}")

        options = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": False,
        }
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=False)
        except Exception as exc:
            raise RuntimeError(
                f"Could not read {provider} audio metadata: {exc}"
            ) from exc

        if not isinstance(info, dict):
            raise RuntimeError(f"{provider} returned no audio metadata")

        entries = info.get("entries")
        raw_tracks = (
            [entry for entry in entries if isinstance(entry, dict)]
            if entries is not None
            else [info]
        )
        total = len(raw_tracks)
        tracks = [
            cls._track(entry, provider, index, total, url if entries is None else "")
            for index, entry in enumerate(raw_tracks, 1)
        ]
        tracks = [track for track in tracks if track.source_url]
        if not tracks:
            raise RuntimeError(f"No playable {provider} tracks were found")

        title = str(info.get("title") or tracks[0].title)
        author = str(
            info.get("uploader")
            or info.get("artist")
            or info.get("creator")
            or tracks[0].primary_artist
        )
        source_type = f"{provider}_playlist" if entries is not None else provider
        return PlaylistInfo(
            title=title,
            author=author,
            description=str(info.get("description") or ""),
            cover_url=info.get("thumbnail"),
            tracks=tracks,
            source_url=url,
            source_type=source_type,
        )

    @staticmethod
    def _track(
        entry: dict, provider: str, index: int, total: int, fallback_url: str
    ) -> TrackMetadata:
        artist = str(
            entry.get("artist")
            or entry.get("uploader")
            or entry.get("creator")
            or "Unknown Artist"
        )
        release_year = normalize_release_year(
            entry.get("release_date") or entry.get("upload_date")
        )
        duration_value = entry.get("duration") or 0
        try:
            duration = max(0.0, float(duration_value))
        except (TypeError, ValueError):
            duration = 0.0
        track_number = entry.get("track_number") or index
        try:
            track_number = max(1, int(track_number))
        except (TypeError, ValueError):
            track_number = index

        source_url = (
            entry.get("webpage_url")
            or entry.get("original_url")
            or entry.get("url")
            or fallback_url
        )
        if not str(source_url).startswith(("http://", "https://")):
            source_url = fallback_url

        return TrackMetadata(
            title=str(entry.get("title") or "Unknown title"),
            artists=[artist],
            album=str(entry.get("album") or "Single"),
            album_artist=artist,
            duration_seconds=duration,
            track_number=track_number,
            total_tracks=max(1, total),
            release_year=release_year,
            genre=str(entry.get("genre") or "") or None,
            cover_url=entry.get("thumbnail"),
            source_url=str(source_url) or None,
            source_id=str(entry.get("id") or "") or None,
            source_provider=provider,
        )


class ExternalSourceProvider:
    """Provider adapter for Bandcamp and SoundCloud pages."""

    name = "external"

    def can_handle_url(self, url: str) -> bool:
        return ExternalSourceResolver.provider_for_url(url) is not None

    async def resolve_url(
        self, url: str, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        key = provider_cache_key("resolve", self.name, url, ctx=ctx)

        async def load() -> dict:
            playlist = await run_blocking(ExternalSourceResolver.resolve, url, ctx=ctx)
            return playlist_to_dict(playlist)

        data = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return playlist_from_dict(data)

    async def search(
        self, query: str, limit: int, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        if ctx is not None and ctx.cancellation is not None:
            ctx.cancellation.raise_if_cancelled()
        return PlaylistInfo(
            title=query,
            description="External sources do not support free-text search",
            tracks=[],
            source_url=query,
            source_type="external_search",
        )

    async def find_candidates(
        self, track: TrackMetadata, ctx: RequestContext | None = None
    ) -> list[Candidate]:
        if ctx is not None and ctx.cancellation is not None:
            ctx.cancellation.raise_if_cancelled()
        source_url = track.source_url or ""
        provider = ExternalSourceResolver.provider_for_url(source_url)
        if provider is None:
            return []
        return [
            Candidate(
                url=source_url,
                title=track.title,
                provider=provider,
                source_id=track.source_id,
                duration_seconds=track.duration_seconds or None,
                confidence=1.0,
            )
        ]


__all__ = ["ExternalSourceProvider", "ExternalSourceResolver"]
