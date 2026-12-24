from __future__ import annotations

import re
import urllib.parse
from pathlib import Path
from typing import Any, ClassVar

import yt_dlp

from openaudio.core.ytdlp_utils import cookie_options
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


class YouTubeExtractor:
    YDL_EXTRACTOR_ARGS: ClassVar[dict[str, Any]] = {
        "youtube": {
            "player_client": ["android", "web", "mweb"],
        }
    }

    @classmethod
    def is_youtube_url(cls, url: str) -> bool:
        if not url:
            return False
        clean = url.strip().lower()
        try:
            host = (
                urllib.parse.urlparse(
                    clean if "://" in clean else f"//{clean}"
                ).hostname
                or ""
            )
        except ValueError:
            return False
        return host in (
            "youtube.com",
            "youtu.be",
            "youtube-nocookie.com",
        ) or host.endswith((".youtube.com", ".youtu.be", ".youtube-nocookie.com"))

    @classmethod
    def parse_video_id(cls, url: str) -> str | None:
        if not url:
            return None

        clean = url.strip()

        match_short = re.search(r"youtu\.be/([a-zA-Z0-9_-]{11})", clean)
        if match_short:
            return match_short.group(1)

        match_embed = re.search(
            r"youtube\.com/(?:shorts|embed)/([a-zA-Z0-9_-]{11})", clean
        )
        if match_embed:
            return match_embed.group(1)

        parsed = urllib.parse.urlparse(clean)
        if "youtube.com" in parsed.netloc:
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("v"):
                v_id = qs["v"][0]
                if len(v_id) == 11:
                    return v_id

        match_v = re.search(r"[?&]v=([a-zA-Z0-9_-]{11})", clean)
        if match_v:
            return match_v.group(1)

        return None

    @classmethod
    def is_playlist_url(cls, url: str) -> bool:
        video_id = cls.parse_video_id(url)
        if video_id:
            return False
        return "/playlist" in url or "list=" in url or "/browse/MPREb_" in url

    @classmethod
    def _release_year(cls, info: dict) -> str | None:
        return normalize_release_year(
            info.get("release_year")
            or info.get("release_date")
            or info.get("upload_date")
        )

    @classmethod
    def get_best_thumbnail(cls, info: dict) -> str | None:
        thumbs = info.get("thumbnails", [])
        if not thumbs:
            return info.get("thumbnail")

        valid_thumbs = [
            t for t in thumbs if "storyboard" not in t.get("url", "").lower()
        ]
        if not valid_thumbs:
            valid_thumbs = thumbs

        sorted_thumbs = sorted(
            valid_thumbs,
            key=lambda t: (
                (t.get("height", 0) or 0) * (t.get("width", 0) or 0)
                or (t.get("preference", 0) or 0)
            ),
            reverse=True,
        )
        return sorted_thumbs[0].get("url")

    @classmethod
    def get_metadata(
        cls, url: str, cookie_file: Path | str | None = None
    ) -> PlaylistInfo:
        video_id = cls.parse_video_id(url)

        if video_id:
            canonical_url = f"https://www.youtube.com/watch?v={video_id}"
            return cls._fetch_single_track(canonical_url, video_id, cookie_file)
        else:
            return cls._fetch_playlist(url, cookie_file)

    @classmethod
    def _fetch_single_track(
        cls,
        canonical_url: str,
        video_id: str,
        cookie_file: Path | str | None = None,
    ) -> PlaylistInfo:
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "skip_download": True,
            "extractor_args": cls.YDL_EXTRACTOR_ARGS,
            **cookie_options(cookie_file),
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(canonical_url, download=False)
            except Exception as e:
                raise RuntimeError(f"Failed to fetch YouTube song: {e}") from e

        if not info:
            raise ValueError(f"Could not retrieve video info for ID: {video_id}")

        title = info.get("track") or info.get("title") or "YouTube Track"
        uploader = (
            info.get("artist")
            or info.get("creator")
            or info.get("uploader")
            or info.get("channel")
            or "Unknown Artist"
        )
        duration = info.get("duration", 0) or 0
        thumbnail = cls.get_best_thumbnail(info)
        album = info.get("album") or "Single"
        release_year = cls._release_year(info)

        artist_name = uploader
        track_title = title
        if " - " in title and not info.get("track"):
            parts = title.split(" - ", 1)
            artist_name = parts[0].strip()
            track_title = parts[1].strip()

        track_title = re.sub(
            r"\s*[\(\[](Official\s*(Audio|Video|Music\s*Video|Lyric\s*Video|HD|4K)?|Lyrics|Audio)[\)\]]",
            "",
            track_title,
            flags=re.IGNORECASE,
        ).strip()

        track = TrackMetadata(
            title=track_title,
            artists=[artist_name],
            album=album,
            album_artist=artist_name,
            duration_seconds=float(duration),
            track_number=1,
            total_tracks=1,
            release_year=release_year,
            cover_url=thumbnail,
            source_url=canonical_url,
            source_id=video_id,
            source_provider="youtube",
            youtube_id=video_id,
            youtube_url=canonical_url,
        )

        return PlaylistInfo(
            title=track_title,
            author=artist_name,
            description=info.get("description", ""),
            cover_url=thumbnail,
            tracks=[track],
            source_url=canonical_url,
            source_type="youtube_track",
        )

    @classmethod
    def _fetch_playlist(
        cls, url: str, cookie_file: Path | str | None = None
    ) -> PlaylistInfo:
        ydl_opts = {
            "extract_flat": "in_playlist",
            "skip_download": True,
            "quiet": True,
            "no_warnings": True,
            "playlistend": 500,
            "extractor_args": cls.YDL_EXTRACTOR_ARGS,
            **cookie_options(cookie_file),
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(url, download=False)
            except Exception as e:
                raise RuntimeError(f"Failed to fetch YouTube playlist: {e}") from e

        if not info:
            raise ValueError(f"Could not retrieve playlist info from URL: {url}")

        if "entries" not in info or not info.get("entries"):
            vid = info.get("id")
            canon = f"https://www.youtube.com/watch?v={vid}" if vid else url
            return cls._fetch_single_track(canon, vid or "", cookie_file)

        playlist_title = info.get("title") or "YouTube Playlist"
        author = info.get("uploader") or info.get("channel") or "YouTube"
        cover_url = cls.get_best_thumbnail(info)

        raw_entries = [
            entry
            for entry in (info.get("entries") or [])
            if isinstance(entry, dict) and entry.get("id")
        ]
        if not raw_entries:
            raise ValueError(f"No playable tracks found in YouTube playlist: {url}")
        tracks: list[TrackMetadata] = []
        total = len(raw_entries)

        for idx, entry in enumerate(raw_entries, 1):
            v_id = entry.get("id")
            v_url = f"https://www.youtube.com/watch?v={v_id}"
            v_title = entry.get("title") or f"Track {idx}"
            v_uploader = entry.get("uploader") or entry.get("channel") or author
            v_dur = entry.get("duration", 0) or 0
            v_thumb = cls.get_best_thumbnail(entry) or cover_url

            artist_name = v_uploader
            track_title = v_title
            if " - " in v_title:
                parts = v_title.split(" - ", 1)
                artist_name = parts[0].strip()
                track_title = parts[1].strip()

            track_title = re.sub(
                r"\s*[\(\[](Official\s*(Audio|Video|Music\s*Video|Lyric\s*Video|HD|4K)?|Lyrics|Audio)[\)\]]",
                "",
                track_title,
                flags=re.IGNORECASE,
            ).strip()

            tracks.append(
                TrackMetadata(
                    title=track_title,
                    artists=[artist_name],
                    album=playlist_title,
                    album_artist=author,
                    duration_seconds=float(v_dur),
                    track_number=idx,
                    total_tracks=total,
                    release_year=cls._release_year(entry),
                    cover_url=v_thumb,
                    source_url=v_url,
                    source_id=v_id,
                    source_provider="youtube",
                    youtube_id=v_id,
                    youtube_url=v_url,
                )
            )

        return PlaylistInfo(
            title=playlist_title,
            author=author,
            description=info.get("description", ""),
            cover_url=cover_url,
            tracks=tracks,
            source_url=url,
            source_type="youtube_playlist",
        )

    @classmethod
    def search(
        cls,
        query: str,
        limit: int = 10,
        cookie_file: Path | str | None = None,
    ) -> PlaylistInfo:
        """Search YouTube for *query* without downloading audio."""

        text = (query or "").strip()
        if not text or limit <= 0:
            return PlaylistInfo(
                title=text,
                tracks=[],
                source_url=f"ytsearch:{text}",
                source_type="youtube_search",
            )
        ydl_opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "extract_flat": "in_playlist",
            "playlistend": int(limit),
            "extractor_args": cls.YDL_EXTRACTOR_ARGS,
            **cookie_options(cookie_file),
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(f"ytsearch{int(limit)}:{text}", download=False)
            except Exception as exc:
                raise RuntimeError(f"Failed to search YouTube: {exc}") from exc
        if not isinstance(info, dict):
            return PlaylistInfo(
                title=text,
                tracks=[],
                source_url=f"ytsearch:{text}",
                source_type="youtube_search",
            )
        raw_entries = [
            entry
            for entry in (info.get("entries") or [])
            if isinstance(entry, dict) and entry.get("id")
        ][: int(limit)]
        tracks: list[TrackMetadata] = []
        total = len(raw_entries)
        for idx, entry in enumerate(raw_entries, 1):
            video_id = str(entry.get("id"))
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            raw_title = str(entry.get("title") or f"Track {idx}")
            uploader = str(
                entry.get("uploader")
                or entry.get("channel")
                or entry.get("artist")
                or "Unknown Artist"
            )
            artist = uploader
            title = raw_title
            if " - " in raw_title:
                artist, title = (part.strip() for part in raw_title.split(" - ", 1))
            title = (
                re.sub(
                    r"\s*[\(\[](Official\s*(Audio|Video|Music\s*Video|Lyric\s*Video|HD|4K)?|Lyrics|Audio)[\)\]]",
                    "",
                    title,
                    flags=re.IGNORECASE,
                ).strip()
                or raw_title
            )
            try:
                duration = float(entry.get("duration") or 0)
            except (TypeError, ValueError):
                duration = 0.0
            tracks.append(
                TrackMetadata(
                    title=title,
                    artists=[artist],
                    album=str(entry.get("album") or "Single"),
                    album_artist=artist,
                    duration_seconds=duration,
                    track_number=idx,
                    total_tracks=total,
                    release_year=cls._release_year(entry),
                    cover_url=cls.get_best_thumbnail(entry),
                    source_url=video_url,
                    source_id=video_id,
                    source_provider="youtube",
                    youtube_id=video_id,
                    youtube_url=video_url,
                )
            )
        return PlaylistInfo(
            title=text,
            author="YouTube",
            tracks=tracks,
            source_url=f"https://www.youtube.com/results?search_query={urllib.parse.quote(text)}",
            source_type="youtube_search",
        )


class YouTubeProvider:
    """Catalog and audio-source adapter around :class:`YouTubeExtractor`."""

    name = "youtube"

    def can_handle_url(self, url: str) -> bool:
        return YouTubeExtractor.is_youtube_url(url)

    @staticmethod
    def _cookie_file(ctx: RequestContext | None) -> Any:
        if ctx is None:
            return None
        return ctx.metadata.get("cookie_file")

    async def resolve_url(
        self, url: str, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        cookie_file = self._cookie_file(ctx)
        key = provider_cache_key(
            "resolve", self.name, url, str(cookie_file or ""), ctx=ctx
        )

        async def load() -> dict:
            playlist = await run_blocking(
                YouTubeExtractor.get_metadata,
                url,
                cookie_file=cookie_file,
                ctx=ctx,
            )
            return playlist_to_dict(playlist)

        data = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return playlist_from_dict(data)

    async def search(
        self, query: str, limit: int, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        cookie_file = self._cookie_file(ctx)
        key = provider_cache_key(
            "search", self.name, query, int(limit), str(cookie_file or ""), ctx=ctx
        )

        async def load() -> dict:
            playlist = await run_blocking(
                YouTubeExtractor.search,
                query,
                limit=limit,
                cookie_file=cookie_file,
                ctx=ctx,
            )
            return playlist_to_dict(playlist)

        data = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return playlist_from_dict(data)

    async def find_candidates(
        self, track: TrackMetadata, ctx: RequestContext | None = None
    ) -> list[Candidate]:
        from openaudio.core.matcher import AudioMatcher

        cookie_file = self._cookie_file(ctx)
        if cookie_file:
            ranked = await run_blocking(
                AudioMatcher.get_ranked_candidates,
                track,
                cookie_file=cookie_file,
                ctx=ctx,
            )
        else:
            ranked = await run_blocking(
                AudioMatcher.get_ranked_candidates, track, ctx=ctx
            )
        candidates: list[Candidate] = []
        for url, score in ranked or []:
            video_id = YouTubeExtractor.parse_video_id(str(url))
            raw_score = float(score or 0.0)
            confidence = raw_score / 100.0 if raw_score > 1.0 else raw_score
            candidates.append(
                Candidate(
                    url=str(url),
                    title=track.title,
                    provider=self.name,
                    source_id=video_id,
                    duration_seconds=track.duration_seconds or None,
                    confidence=max(0.0, min(1.0, confidence)),
                )
            )
        return candidates


__all__ = ["YouTubeExtractor", "YouTubeProvider"]
