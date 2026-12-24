from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import time
import urllib.parse
from collections import OrderedDict
from contextlib import contextmanager
from typing import Any, ClassVar

import requests

from openaudio.domain.models import (
    PlaylistInfo,
    TrackMetadata,
    normalize_release_year,
)
from openaudio.providers.base import RequestContext
from openaudio.providers.cache import (
    DETAIL_TTL,
    SEARCH_TTL,
    cached_provider_value,
    get_provider_cache,
    playlist_from_dict,
    playlist_to_dict,
    provider_cache_key,
    run_blocking,
)

logger = logging.getLogger(__name__)


class SpotifyCatalog:
    """Thread-safe, rate-limited access to the credential-free catalog.

    Downloads run in a thread pool, and several of those threads may need to
    fill missing metadata at the same time. The unofficial client is shared,
    cached and throttled so concurrent workers do not hammer Spotify.
    """

    MIN_INTERVAL = 0.35
    SEARCH_CACHE_SIZE = 64
    TRACK_CACHE_SIZE = 128

    _client: Any = None
    _lock = threading.RLock()
    _last_call = 0.0
    _search_cache: ClassVar[OrderedDict[tuple[str, int], list[dict]]] = OrderedDict()
    _track_cache: ClassVar[OrderedDict[str, dict]] = OrderedDict()

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._client = None
            cls._last_call = 0.0
            cls._search_cache.clear()
            cls._track_cache.clear()
        try:
            cache = get_provider_cache()
            cache.invalidate("search:spotify:")
            cache.invalidate("detail:spotify:")
        except Exception:
            logger.debug("Could not clear provider cache", exc_info=True)

    @classmethod
    def _get_client(cls) -> Any:
        if cls._client is None:
            from spotipyfree import Spotify

            cls._client = Spotify()
        return cls._client

    @classmethod
    def _throttle(cls) -> None:
        wait = cls.MIN_INTERVAL - (time.monotonic() - cls._last_call)
        if wait > 0:
            time.sleep(wait)
        cls._last_call = time.monotonic()

    @classmethod
    @contextmanager
    def session(cls):
        """Yield the shared client while holding the catalog lock."""

        with cls._lock:
            client = cls._get_client()
            cls._throttle()
            yield client

    @classmethod
    def search_tracks(cls, query: str, limit: int = 20) -> list[dict]:
        text = (query or "").strip()
        if not text:
            return []

        key = (text.casefold(), limit)
        with cls._lock:
            cached = cls._search_cache.get(key)
            if cached is not None:
                cls._search_cache.move_to_end(key)
                return list(cached)

        cache_key = provider_cache_key("search", "spotify", text.casefold(), int(limit))
        try:
            cached = get_provider_cache().get(cache_key)
        except Exception:
            cached = None
        if isinstance(cached, list):
            with cls._lock:
                cls._search_cache[key] = list(cached)
                cls._search_cache.move_to_end(key)
            return list(cached)

        with cls.session() as client:
            data = client.search(text)

        items = ((data or {}).get("tracks") or {}).get("items") or []
        results = [item for item in items[:limit] if isinstance(item, dict)]

        with cls._lock:
            cls._search_cache[key] = results
            cls._search_cache.move_to_end(key)
            while len(cls._search_cache) > cls.SEARCH_CACHE_SIZE:
                cls._search_cache.popitem(last=False)
        try:
            get_provider_cache().set(cache_key, results, ttl=SEARCH_TTL)
        except Exception:
            logger.debug("Could not write search cache", exc_info=True)
        return list(results)

    @classmethod
    def track_details(cls, track_id: str) -> dict:
        """Return the full Spotify track object, with album year and covers.

        Search hits omit the album release date and image list, so enrichment
        asks for the track once when the search result is not enough.
        """

        text = (track_id or "").strip()
        if not text:
            return {}

        with cls._lock:
            cached = cls._track_cache.get(text)
            if cached is not None:
                cls._track_cache.move_to_end(text)
                return dict(cached)

        cache_key = provider_cache_key("detail", "spotify", text)
        try:
            cached = get_provider_cache().get(cache_key)
        except Exception:
            cached = None
        if isinstance(cached, dict):
            with cls._lock:
                cls._track_cache[text] = dict(cached)
                cls._track_cache.move_to_end(text)
            return dict(cached)

        with cls.session() as client:
            data = client.track(text)

        result = data if isinstance(data, dict) else {}
        with cls._lock:
            cls._track_cache[text] = result
            cls._track_cache.move_to_end(text)
            while len(cls._track_cache) > cls.TRACK_CACHE_SIZE:
                cls._track_cache.popitem(last=False)
        try:
            get_provider_cache().set(cache_key, result, ttl=DETAIL_TTL)
        except Exception:
            logger.debug("Could not write track detail cache", exc_info=True)
        return dict(result)

    @classmethod
    async def search_tracks_async(
        cls,
        query: str,
        limit: int = 20,
        ctx: RequestContext | None = None,
    ) -> list[dict]:
        key = provider_cache_key(
            "search", "spotify", (query or "").strip().casefold(), int(limit), ctx=ctx
        )

        async def load() -> list:
            return await run_blocking(cls.search_tracks, query, limit=limit, ctx=ctx)

        result = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return list(result or [])

    @classmethod
    async def track_details_async(
        cls,
        track_id: str,
        ctx: RequestContext | None = None,
    ) -> dict:
        text = (track_id or "").strip()
        if not text:
            return {}
        key = provider_cache_key("detail", "spotify", text, ctx=ctx)

        async def load() -> dict:
            return await run_blocking(cls.track_details, text, ctx=ctx)

        result = await cached_provider_value(key, load, ttl=DETAIL_TTL)
        return dict(result or {})

    @classmethod
    async def track_details_many_async(
        cls,
        track_ids: list[str],
        *,
        concurrency: int = 4,
        ctx: RequestContext | None = None,
    ) -> list[dict]:
        """Fetch full track objects concurrently with a bounded semaphore."""

        ids = [str(track_id or "").strip() for track_id in track_ids]
        if not ids:
            return []
        semaphore = asyncio.Semaphore(max(1, int(concurrency)))

        async def fetch(track_id: str) -> dict:
            async with semaphore:
                if ctx is not None and ctx.cancellation is not None:
                    ctx.cancellation.raise_if_cancelled()
                if not track_id:
                    return {}
                return await cls.track_details_async(track_id, ctx=ctx)

        return list(await asyncio.gather(*(fetch(track_id) for track_id in ids)))

    @classmethod
    def merge_track_details(cls, item: dict, details: dict) -> dict:
        """Merge a full track object into a search hit, keeping both albums."""

        album = item.get("album")
        album = album if isinstance(album, dict) else {}
        detail_album = details.get("album")
        detail_album = detail_album if isinstance(detail_album, dict) else {}
        merged = {**item, **details}
        merged["album"] = {**album, **detail_album}
        merged["external_ids"] = {
            **(item.get("external_ids") or {}),
            **(details.get("external_ids") or {}),
        }
        return merged


class SpotifyExtractor:
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

    @classmethod
    def is_spotify_url(cls, url: str) -> bool:
        if not url:
            return False
        clean = url.strip().lower()
        if clean.startswith("spotify:"):
            return True
        try:
            host = (
                urllib.parse.urlparse(
                    clean if "://" in clean else f"//{clean}"
                ).hostname
                or ""
            )
        except ValueError:
            return False
        return host == "spotify.com" or host.endswith(".spotify.com")

    @classmethod
    def parse_spotify_link(cls, url: str) -> tuple[str | None, str | None]:
        if not url:
            return None, None

        clean_url = url.strip()

        if clean_url.startswith("spotify:"):
            parts = clean_url.split(":")
            if len(parts) >= 3:
                return parts[1], parts[2]

        try:
            parsed = urllib.parse.urlparse(clean_url)
            path_parts = [p for p in parsed.path.split("/") if p]
            if len(path_parts) >= 2:
                if path_parts[0] in ("track", "playlist", "album", "artist"):
                    return path_parts[0], path_parts[1].split("?")[0]
                elif len(path_parts) >= 3 and path_parts[1] in (
                    "track",
                    "playlist",
                    "album",
                    "artist",
                ):
                    return path_parts[1], path_parts[2].split("?")[0]
        except Exception:
            pass

        match = re.search(
            r"(track|playlist|album|artist)[/:]([a-zA-Z0-9]{22})", clean_url
        )
        if match:
            return match.group(1), match.group(2)

        return None, None

    @staticmethod
    def _duration_seconds(duration_ms: Any) -> float:
        try:
            return float(duration_ms or 0) / 1000.0
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _first_image(images: Any) -> str | None:
        if not isinstance(images, list):
            return None
        best_url: str | None = None
        best_area = -1
        for image in images:
            if not isinstance(image, dict):
                continue
            url = image.get("url")
            if not url:
                continue
            area = (image.get("width") or 0) * (image.get("height") or 0)
            if area >= best_area:
                best_area = area
                best_url = url
        return best_url

    @classmethod
    def _artist_names(cls, artists: Any) -> list[str]:
        names: list[str] = []
        if not isinstance(artists, list):
            return names
        for artist in artists:
            name: Any = None
            if isinstance(artist, dict):
                name = artist.get("name")
                profile = artist.get("profile")
                if not name and isinstance(profile, dict):
                    name = profile.get("name")
            elif isinstance(artist, str):
                name = artist
            if isinstance(name, str) and name and name not in names:
                names.append(name)
        return names

    @classmethod
    def extract_cover_art(cls, entity: dict) -> str | None:
        if not isinstance(entity, dict):
            return None

        visual_identity = entity.get("visualIdentity")
        vis_images = (
            visual_identity.get("image") if isinstance(visual_identity, dict) else None
        )
        if isinstance(vis_images, list) and vis_images:
            sorted_imgs = sorted(
                [img for img in vis_images if isinstance(img, dict)],
                key=lambda x: (
                    x.get("maxHeight", 0)
                    or x.get("maxWidth", 0)
                    or x.get("height", 0)
                    or 0
                ),
                reverse=True,
            )
            if sorted_imgs:
                return sorted_imgs[0].get("url")

        cover_art = entity.get("coverArt")
        cover_sources = (
            cover_art.get("sources") if isinstance(cover_art, dict) else None
        )
        if isinstance(cover_sources, list) and cover_sources:
            sorted_sources = sorted(
                [src for src in cover_sources if isinstance(src, dict)],
                key=lambda x: x.get("height", 0) or x.get("width", 0) or 0,
                reverse=True,
            )
            if sorted_sources:
                return sorted_sources[0].get("url")

        album = entity.get("album")
        album_images = album.get("images") if isinstance(album, dict) else None
        imgs = entity.get("images") or album_images or []
        if isinstance(imgs, list) and imgs:
            sorted_imgs = sorted(
                [img for img in imgs if isinstance(img, dict)],
                key=lambda x: x.get("height", 0) or 0,
                reverse=True,
            )
            if sorted_imgs:
                return sorted_imgs[0].get("url")

        return None

    @classmethod
    def get_metadata(
        cls, url: str, client_id: str = "", client_secret: str = ""
    ) -> PlaylistInfo:
        entity_type, entity_id = cls.parse_spotify_link(url)
        if not entity_type or not entity_id:
            raise ValueError(f"Invalid Spotify link: {url}")

        # Credential-free catalog lookup. This is tried first so the app works
        # without a Spotify developer account.
        try:
            return cls._fetch_via_spotipyfree(entity_type, entity_id, url)
        except Exception:
            logger.debug("spotipyfree lookup failed for %s", url, exc_info=True)

        # Official Web API remains available for users who configured
        # client credentials.
        if client_id and client_secret:
            try:
                return cls._fetch_via_api(
                    entity_type, entity_id, client_id, client_secret, url
                )
            except Exception:
                logger.debug(
                    "Official Spotify API lookup failed for %s", url, exc_info=True
                )

        return cls._fetch_via_embed(entity_type, entity_id, url)

    @classmethod
    def _fetch_via_embed(
        cls, entity_type: str, entity_id: str, original_url: str
    ) -> PlaylistInfo:
        embed_url = f"https://open.spotify.com/embed/{entity_type}/{entity_id}"
        headers = {"User-Agent": cls.USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}

        try:
            resp = requests.get(embed_url, headers=headers, timeout=12)
            resp.raise_for_status()
            html = resp.text
        except Exception:
            return cls._fetch_via_oembed(entity_type, entity_id, original_url)

        match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html)
        if not match:
            return cls._fetch_via_oembed(entity_type, entity_id, original_url)

        token = ""
        try:
            data = json.loads(match.group(1))
            page_props = data.get("props", {}).get("pageProps", {})
            state = page_props.get("state", {}).get("data", {})
            entity = state.get("entity", {})
            session = page_props.get("state", {}).get("settings", {}).get("session", {})
            token = session.get("accessToken", "")
        except Exception:
            return cls._fetch_via_oembed(entity_type, entity_id, original_url)

        if not entity:
            return cls._fetch_via_oembed(entity_type, entity_id, original_url)

        if entity_type == "track":
            return cls._parse_embed_track(entity, original_url)
        elif entity_type == "playlist":
            return cls._parse_embed_playlist(
                entity, original_url, token=token, entity_id=entity_id
            )
        elif entity_type == "album":
            return cls._parse_embed_album(entity, original_url)
        elif entity_type == "artist":
            return cls._parse_embed_artist(entity, entity_id, original_url)

        raise ValueError(f"Unsupported Spotify entity type: {entity_type}")

    @classmethod
    def _parse_embed_track(cls, entity: dict, original_url: str) -> PlaylistInfo:
        title = entity.get("name") or entity.get("title") or "Unknown Track"
        artists: list[str] = []
        raw_artists = entity.get("artists", [])
        if isinstance(raw_artists, list):
            for artist in raw_artists:
                if isinstance(artist, dict):
                    name = artist.get("name")
                    if isinstance(name, str) and name:
                        artists.append(name)

        subtitle = entity.get("subtitle")
        if not artists and isinstance(subtitle, str) and subtitle:
            artists.append(subtitle)
        if not artists:
            artists = ["Unknown Artist"]

        album_obj = entity.get("album")
        album_name = (
            album_obj.get("name") if isinstance(album_obj, dict) else None
        ) or "Single"
        duration_sec = cls._duration_seconds(entity.get("duration"))

        cover_url = cls.extract_cover_art(entity)
        release_date = entity.get("releaseDate", {})
        release_year = (
            normalize_release_year(release_date.get("year"))
            if isinstance(release_date, dict)
            else None
        )

        track = TrackMetadata(
            title=title,
            artists=artists,
            album=album_name,
            album_artist=artists[0],
            duration_seconds=duration_sec,
            track_number=1,
            total_tracks=1,
            release_year=release_year,
            cover_url=cover_url,
            source_url=original_url,
            source_id=entity.get("id"),
            source_provider="spotify",
        )

        return PlaylistInfo(
            title=title,
            author=artists[0],
            description=f"Track by {', '.join(artists)}",
            cover_url=cover_url,
            tracks=[track],
            source_url=original_url,
            source_type="spotify_track",
        )

    @classmethod
    def _fetch_playlist_pathfinder(
        cls, entity_id: str, token: str, offset: int = 100
    ) -> list[dict]:
        url = "https://api-partner.spotify.com/pathfinder/v1/query"
        sha256 = "a65e12194ed5fc443a1cdebed5fabe33ca5b07b987185d63c72483867ad13cb4"
        headers = {
            "Authorization": f"Bearer {token}",
            "app-platform": "WebPlayer",
            "User-Agent": cls.USER_AGENT,
        }
        collected = []
        curr_offset = offset
        while True:
            variables = {
                "uri": f"spotify:playlist:{entity_id}",
                "offset": curr_offset,
                "limit": 100,
                "enableWatchFeedEntrypoint": False,
            }
            params = {
                "operationName": "fetchPlaylist",
                "variables": json.dumps(variables, separators=(",", ":")),
                "extensions": json.dumps(
                    {"persistedQuery": {"version": 1, "sha256Hash": sha256}},
                    separators=(",", ":"),
                ),
            }
            try:
                resp = requests.get(url, params=params, headers=headers, timeout=12)
                if resp.status_code != 200:
                    break
                content = (
                    resp.json().get("data", {}).get("playlistV2", {}).get("content", {})
                )
                items = content.get("items", [])
                total_count = content.get("totalCount", 0)
                if not items:
                    break
                for it in items:
                    t_data = it.get("itemV2", {}).get("data", {})
                    if t_data.get("__typename") == "Track":
                        title = t_data.get("name")
                        if not title:
                            continue
                        artists = [
                            a.get("profile", {}).get("name")
                            for a in t_data.get("artists", {}).get("items", [])
                            if a.get("profile", {}).get("name")
                        ]
                        dur_ms = t_data.get("trackDuration", {}).get(
                            "totalMilliseconds", 0
                        )
                        uri = t_data.get("uri", "")
                        tid = uri.split(":")[-1] if uri else ""
                        sources = (
                            t_data.get("albumOfTrack", {})
                            .get("coverArt", {})
                            .get("sources", [])
                        )
                        cover = sources[0].get("url") if sources else ""
                        album_name = t_data.get("albumOfTrack", {}).get("name", "")
                        collected.append(
                            {
                                "title": title,
                                "subtitle": ", ".join(artists) if artists else "",
                                "duration": dur_ms,
                                "id": tid,
                                "uid": tid,
                                "cover": cover,
                                "album": album_name,
                            }
                        )
                curr_offset += len(items)
                if total_count and curr_offset >= total_count:
                    break
            except Exception:
                break
        return collected

    @staticmethod
    def _embed_track_id(item: dict) -> str:
        value = item.get("uid") or item.get("id")
        if not value:
            uri = item.get("uri")
            if isinstance(uri, str) and uri:
                value = uri.split(":")[-1]
        return str(value) if value else ""

    @classmethod
    def _parse_embed_playlist(
        cls, entity: dict, original_url: str, token: str = "", entity_id: str = ""
    ) -> PlaylistInfo:
        playlist_title = entity.get("name") or entity.get("title") or "Spotify Playlist"
        owner = entity.get("owner")
        owner_name = owner.get("name") if isinstance(owner, dict) else None
        author = entity.get("subtitle") or owner_name or "Spotify"
        description = entity.get("description") or ""

        cover_url = cls.extract_cover_art(entity)

        raw_tracks = list(entity.get("trackList") or [])
        if token and entity_id and len(raw_tracks) >= 100:
            extra_tracks = cls._fetch_playlist_pathfinder(
                entity_id, token, offset=len(raw_tracks)
            )
            raw_tracks.extend(extra_tracks)

        items = [item for item in raw_tracks if isinstance(item, dict)]
        tracks: list[TrackMetadata] = []
        total = len(items)
        for idx, item in enumerate(items, 1):
            title = item.get("title") or item.get("name") or f"Track {idx}"
            subtitle = item.get("subtitle")
            subtitle_text = subtitle if isinstance(subtitle, str) else ""
            artists = (
                [a.strip() for a in subtitle_text.split(",") if a.strip()]
                if subtitle_text
                else ["Unknown Artist"]
            )
            duration_sec = cls._duration_seconds(item.get("duration"))

            track_cover = item.get("cover") or cls.extract_cover_art(item) or cover_url
            track_id = cls._embed_track_id(item)
            track_url = (
                f"https://open.spotify.com/track/{track_id}"
                if track_id
                else original_url
            )

            album_name = item.get("album") or playlist_title

            tracks.append(
                TrackMetadata(
                    title=title,
                    artists=artists,
                    album=album_name,
                    album_artist=artists[0] if artists else "Various Artists",
                    duration_seconds=duration_sec,
                    track_number=idx,
                    total_tracks=total,
                    cover_url=track_cover,
                    source_url=track_url,
                    source_id=track_id,
                    source_provider="spotify",
                )
            )

        return PlaylistInfo(
            title=playlist_title,
            author=author,
            description=description,
            cover_url=cover_url,
            tracks=tracks,
            source_url=original_url,
            source_type="spotify_playlist",
        )

    @classmethod
    def _parse_embed_album(cls, entity: dict, original_url: str) -> PlaylistInfo:
        album_title = entity.get("name") or entity.get("title") or "Spotify Album"
        author = entity.get("subtitle") or "Unknown Artist"

        cover_url = cls.extract_cover_art(entity)

        raw_tracks = entity.get("trackList") or []
        items = [item for item in raw_tracks if isinstance(item, dict)]
        tracks: list[TrackMetadata] = []

        total = len(items)
        for idx, item in enumerate(items, 1):
            title = item.get("title") or item.get("name") or f"Track {idx}"
            subtitle = item.get("subtitle")
            subtitle_text = (
                subtitle if isinstance(subtitle, str) and subtitle else author
            )
            artists = (
                [a.strip() for a in subtitle_text.split(",") if a.strip()]
                if subtitle_text
                else [author]
            )
            duration_sec = cls._duration_seconds(item.get("duration"))

            track_cover = cls.extract_cover_art(item) or cover_url
            track_id = cls._embed_track_id(item)
            track_url = (
                f"https://open.spotify.com/track/{track_id}"
                if track_id
                else original_url
            )

            tracks.append(
                TrackMetadata(
                    title=title,
                    artists=artists,
                    album=album_title,
                    album_artist=author,
                    duration_seconds=duration_sec,
                    track_number=idx,
                    total_tracks=total,
                    cover_url=track_cover,
                    source_url=track_url,
                    source_id=track_id,
                    source_provider="spotify",
                )
            )

        return PlaylistInfo(
            title=album_title,
            author=author,
            description=f"Album by {author}",
            cover_url=cover_url,
            tracks=tracks,
            source_url=original_url,
            source_type="spotify_album",
        )

    @classmethod
    def _parse_embed_artist(
        cls, entity: dict, artist_id: str, original_url: str
    ) -> PlaylistInfo:
        artist_name = entity.get("name") or entity.get("title") or "Spotify Artist"
        raw_tracks = entity.get("trackList") or []

        tracks: list[TrackMetadata] = []
        items = [item for item in raw_tracks if isinstance(item, dict)]
        total = len(items)
        for idx, item in enumerate(items, 1):
            title = item.get("title") or item.get("name") or f"Track {idx}"
            artists = [artist_name]
            duration_sec = cls._duration_seconds(item.get("duration"))
            track_id = cls._embed_track_id(item)
            track_url = (
                f"https://open.spotify.com/track/{track_id}"
                if track_id
                else original_url
            )

            tracks.append(
                TrackMetadata(
                    title=title,
                    artists=artists,
                    album=f"{artist_name} - Top Tracks",
                    album_artist=artist_name,
                    duration_seconds=duration_sec,
                    track_number=idx,
                    total_tracks=total,
                    cover_url=cls.extract_cover_art(item)
                    or cls.extract_cover_art(entity),
                    source_url=track_url,
                    source_id=track_id or None,
                    source_provider="spotify",
                )
            )

        return PlaylistInfo(
            title=f"{artist_name} - Popular Tracks",
            author=artist_name,
            description=f"Top tracks for {artist_name}",
            tracks=tracks,
            source_url=original_url,
            source_type="spotify_artist",
        )

    @classmethod
    def _fetch_via_oembed(
        cls, entity_type: str, entity_id: str, original_url: str
    ) -> PlaylistInfo:
        oembed_url = (
            f"https://open.spotify.com/oembed?url={urllib.parse.quote(original_url)}"
        )
        headers = {"User-Agent": cls.USER_AGENT}

        resp = requests.get(oembed_url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        title = data.get("title", "Unknown")
        thumbnail = data.get("thumbnail_url")

        # oEmbed only exposes a name and thumbnail, so it can describe a single
        # track but not the contents of a playlist, album, or artist page.
        # Returning one fake track here would silently download the wrong song.
        if entity_type != "track":
            raise RuntimeError(
                f"Could not resolve Spotify {entity_type} metadata for {original_url}. "
                "Retry later; Spotify may be rate-limiting anonymous lookups."
            )

        track = TrackMetadata(
            title=title,
            artists=["Unknown Artist"],
            album="Spotify",
            cover_url=thumbnail,
            source_url=original_url,
            source_id=entity_id,
            source_provider="spotify",
        )

        return PlaylistInfo(
            title=title,
            author="Spotify",
            cover_url=thumbnail,
            tracks=[track],
            source_url=original_url,
            source_type="spotify_track",
        )

    @classmethod
    def _track_from_spotipyfree(
        cls,
        item: dict,
        index: int,
        total: int,
        fallback_album: str,
        fallback_artist: str,
        fallback_cover: str | None,
        original_url: str,
    ) -> TrackMetadata | None:
        title = item.get("name") or item.get("title")
        if not title:
            return None

        artists = cls._artist_names(item.get("artists")) or [fallback_artist]
        album = item.get("album")
        album_obj = album if isinstance(album, dict) else {}
        album_name = album_obj.get("name") or fallback_album
        cover_url = (
            cls._first_image(album_obj.get("images"))
            or cls.extract_cover_art(album_obj)
            or fallback_cover
        )
        release_date = album_obj.get("release_date")
        source_id = item.get("id") or item.get("track_id")
        external_urls = item.get("external_urls")
        source_url = (
            external_urls.get("spotify") if isinstance(external_urls, dict) else None
        ) or original_url

        return TrackMetadata(
            title=str(title),
            artists=artists,
            album=str(album_name),
            album_artist=artists[0],
            duration_seconds=cls._duration_seconds(item.get("duration_ms")),
            track_number=item.get("track_number") or index,
            total_tracks=total,
            release_year=normalize_release_year(release_date),
            cover_url=cover_url,
            source_url=source_url,
            source_id=source_id,
            source_provider="spotify",
        )

    @classmethod
    def _spotipyfree_track(cls, item: dict, original_url: str) -> PlaylistInfo:
        if not isinstance(item, dict) or not item.get("name"):
            raise RuntimeError(f"spotipyfree returned no track data for {original_url}")
        track = cls._track_from_spotipyfree(
            item,
            index=1,
            total=1,
            fallback_album="Single",
            fallback_artist="Unknown Artist",
            fallback_cover=None,
            original_url=original_url,
        )
        if track is None:
            raise RuntimeError(
                f"spotipyfree returned an unusable track for {original_url}"
            )
        return PlaylistInfo(
            title=track.title,
            author=track.artists[0] if track.artists else "Spotify",
            cover_url=track.cover_url,
            tracks=[track],
            source_url=original_url,
            source_type="spotify_track",
        )

    @classmethod
    def _spotipyfree_playlist(
        cls,
        playlist: dict,
        items: list[dict],
        original_url: str,
    ) -> PlaylistInfo:
        if not isinstance(playlist, dict):
            raise RuntimeError(
                f"spotipyfree returned no playlist data for {original_url}"
            )

        title = playlist.get("name") or "Spotify Playlist"
        owner = playlist.get("owner")
        author = owner.get("display_name") if isinstance(owner, dict) else None
        author = author or "Spotify"
        cover_url = cls._first_image(playlist.get("images"))

        tracks: list[TrackMetadata] = []
        for idx, item in enumerate(
            (entry for entry in items if isinstance(entry, dict)), 1
        ):
            raw_track = item.get("track")
            if not isinstance(raw_track, dict):
                continue
            track = cls._track_from_spotipyfree(
                raw_track,
                index=idx,
                total=0,
                fallback_album=title,
                fallback_artist=author,
                fallback_cover=cover_url,
                original_url=original_url,
            )
            if track is not None:
                tracks.append(track)

        total = len(tracks)
        for idx, track in enumerate(tracks, 1):
            track.track_number = idx
            track.total_tracks = total

        return PlaylistInfo(
            title=title,
            author=author,
            description=playlist.get("description") or "",
            cover_url=cover_url,
            tracks=tracks,
            source_url=original_url,
            source_type="spotify_playlist",
        )

    @classmethod
    def _spotipyfree_album(
        cls,
        album: dict,
        items: list[dict],
        original_url: str,
    ) -> PlaylistInfo:
        if not isinstance(album, dict):
            raise RuntimeError(f"spotipyfree returned no album data for {original_url}")

        title = album.get("name") or "Spotify Album"
        artists = cls._artist_names(album.get("artists"))
        author = artists[0] if artists else "Unknown Artist"
        cover_url = cls._first_image(album.get("images"))
        release_date = album.get("release_date")
        release_year = normalize_release_year(release_date)

        tracks: list[TrackMetadata] = []
        for idx, item in enumerate(
            (entry for entry in items if isinstance(entry, dict)), 1
        ):
            track = cls._track_from_spotipyfree(
                item,
                index=idx,
                total=0,
                fallback_album=title,
                fallback_artist=author,
                fallback_cover=cover_url,
                original_url=original_url,
            )
            if track is None:
                continue
            track.album = title
            track.album_artist = author
            if not track.release_year:
                track.release_year = release_year
            tracks.append(track)

        total = len(tracks)
        for idx, track in enumerate(tracks, 1):
            track.track_number = idx
            track.total_tracks = total

        return PlaylistInfo(
            title=title,
            author=author,
            description=f"Album by {author}",
            cover_url=cover_url,
            tracks=tracks,
            source_url=original_url,
            source_type="spotify_album",
        )

    @classmethod
    def _spotipyfree_artist(
        cls,
        artist: dict,
        results: list[dict],
        original_url: str,
    ) -> PlaylistInfo:
        if not isinstance(artist, dict):
            raise RuntimeError(
                f"spotipyfree returned no artist data for {original_url}"
            )

        name = artist.get("name") or "Spotify Artist"
        cover_url = cls._first_image(artist.get("images"))

        tracks: list[TrackMetadata] = []
        seen = set()
        for item in results:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            names = cls._artist_names(item.get("artists"))
            if not names or names[0].lower() != name.lower():
                continue
            source_id = item.get("id") or item.get("track_id")
            if source_id in seen:
                continue
            track = cls._track_from_spotipyfree(
                item,
                index=len(tracks) + 1,
                total=0,
                fallback_album=f"{name} - Top Tracks",
                fallback_artist=name,
                fallback_cover=cover_url,
                original_url=original_url,
            )
            if track is None:
                continue
            if source_id:
                seen.add(source_id)
            tracks.append(track)
            if len(tracks) >= 20:
                break

        if not tracks:
            raise RuntimeError(f"No tracks found for Spotify artist '{name}'")

        total = len(tracks)
        for idx, track in enumerate(tracks, 1):
            track.track_number = idx
            track.total_tracks = total
            track.album_artist = name

        return PlaylistInfo(
            title=f"{name} - Top Tracks",
            author=name,
            description=f"Top tracks for {name}",
            cover_url=cover_url,
            tracks=tracks,
            source_url=original_url,
            source_type="spotify_artist",
        )

    @classmethod
    def _fetch_via_spotipyfree(
        cls, entity_type: str, entity_id: str, original_url: str
    ) -> PlaylistInfo:
        with SpotifyCatalog.session() as sp:
            if entity_type == "track":
                return cls._spotipyfree_track(sp.track(entity_id), original_url)

            if entity_type == "playlist":
                playlist = sp.playlist(entity_id)
                items = sp.playlist_items(entity_id).get("items", [])
                return cls._spotipyfree_playlist(playlist, items, original_url)

            if entity_type == "album":
                album = sp.album(entity_id)
                items = sp.album_tracks(entity_id).get("items", [])
                return cls._spotipyfree_album(album, items, original_url)

            if entity_type == "artist":
                artist = sp.artist(entity_id)
                results = (
                    sp.search(artist.get("name") or entity_id)
                    .get("tracks", {})
                    .get("items", [])
                )
                return cls._spotipyfree_artist(artist, results, original_url)

        raise ValueError(f"Unsupported Spotify entity type: {entity_type}")

    @classmethod
    def _tracks_from_search(
        cls, query: str, items: list[dict], limit: int
    ) -> list[TrackMetadata]:
        tracks: list[TrackMetadata] = []
        for item in items:
            track = cls._track_from_spotipyfree(
                item,
                index=len(tracks) + 1,
                total=0,
                fallback_album="",
                fallback_artist="Unknown Artist",
                fallback_cover=None,
                original_url=f"https://open.spotify.com/search/{urllib.parse.quote(query)}",
            )
            if track is not None:
                tracks.append(track)
            if len(tracks) >= limit:
                break

        total = len(tracks)
        for idx, track in enumerate(tracks, 1):
            track.track_number = idx
            track.total_tracks = total
        return tracks

    @classmethod
    def search_tracks(cls, query: str, limit: int = 20) -> PlaylistInfo:
        items = SpotifyCatalog.search_tracks(query, limit=limit)
        tracks = cls._tracks_from_search(query, items, limit)
        if not tracks:
            raise RuntimeError(f"No Spotify results found for query: '{query}'")

        first = tracks[0]
        return PlaylistInfo(
            title=query,
            author=first.artists[0] if first.artists else "Spotify",
            cover_url=first.cover_url,
            tracks=tracks,
            source_url=f"https://open.spotify.com/search/{urllib.parse.quote(query)}",
            source_type="spotify_search",
        )

    @classmethod
    def search_track(cls, query: str, limit: int = 20) -> PlaylistInfo:
        playlist = cls.search_tracks(query, limit=limit)
        playlist.tracks = playlist.tracks[:1]
        return playlist

    @classmethod
    def _fetch_via_api(
        cls,
        entity_type: str,
        entity_id: str,
        client_id: str,
        client_secret: str,
        original_url: str,
    ) -> PlaylistInfo:
        import spotipy
        from spotipy.oauth2 import SpotifyClientCredentials

        auth_mgr = SpotifyClientCredentials(
            client_id=client_id, client_secret=client_secret
        )
        sp = spotipy.Spotify(client_credentials_manager=auth_mgr)

        if entity_type == "track":
            t = sp.track(entity_id)
            title = t.get("name") or "Unknown Track"
            artists = [
                a.get("name")
                for a in t.get("artists", [])
                if isinstance(a, dict) and a.get("name")
            ]
            album_obj = t.get("album") or {}
            album = album_obj.get("name", "Single")
            duration_sec = (t.get("duration_ms", 0)) / 1000.0
            images = album_obj.get("images", [])
            cover_url = images[0].get("url") if images else None
            release_date = album_obj.get("release_date", "")

            track = TrackMetadata(
                title=title,
                artists=artists,
                album=album,
                album_artist=artists[0] if artists else "Unknown",
                duration_seconds=duration_sec,
                release_year=normalize_release_year(release_date),
                cover_url=cover_url,
                source_url=original_url,
                source_id=entity_id,
                source_provider="spotify",
            )
            return PlaylistInfo(
                title=title,
                author=artists[0] if artists else "Spotify",
                tracks=[track],
                source_url=original_url,
                source_type="spotify_track",
            )

        elif entity_type == "playlist":
            p = sp.playlist(entity_id)
            title = p.get("name") or "Spotify Playlist"
            author = (p.get("owner") or {}).get("display_name") or "Spotify"
            images = p.get("images", [])
            cover_url = images[0].get("url") if images else None

            tracks: list[TrackMetadata] = []
            results = p.get("tracks", {})
            raw_items = results.get("items", [])

            while results.get("next"):
                results = sp.next(results)
                raw_items.extend(results.get("items", []))

            playlist_tracks = []
            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                t = item.get("track")
                if isinstance(t, dict):
                    playlist_tracks.append(t)

            total = len(playlist_tracks)
            for idx, t in enumerate(playlist_tracks, 1):
                t_name = t.get("name") or f"Track {idx}"
                t_artists = [
                    a.get("name")
                    for a in t.get("artists", [])
                    if isinstance(a, dict) and a.get("name")
                ]
                album_obj = t.get("album") or {}
                t_album = album_obj.get("name") or title
                t_dur = (t.get("duration_ms", 0)) / 1000.0
                t_imgs = album_obj.get("images", [])
                t_cover = t_imgs[0].get("url") if t_imgs else cover_url
                t_rel = album_obj.get("release_date", "")

                tracks.append(
                    TrackMetadata(
                        title=t_name,
                        artists=t_artists,
                        album=t_album,
                        album_artist=t_artists[0] if t_artists else "Unknown",
                        duration_seconds=t_dur,
                        track_number=idx,
                        total_tracks=total,
                        release_year=normalize_release_year(t_rel),
                        cover_url=t_cover,
                        source_url=t.get("external_urls", {}).get(
                            "spotify", original_url
                        ),
                        source_id=t.get("id"),
                        source_provider="spotify",
                    )
                )

            return PlaylistInfo(
                title=title,
                author=author,
                cover_url=cover_url,
                tracks=tracks,
                source_url=original_url,
                source_type="spotify_playlist",
            )

        elif entity_type == "album":
            a = sp.album(entity_id)
            title = a.get("name") or "Spotify Album"
            artists = [
                art.get("name")
                for art in a.get("artists", [])
                if isinstance(art, dict) and art.get("name")
            ]
            author = artists[0] if artists else "Unknown"
            images = a.get("images", [])
            cover_url = images[0].get("url") if images else None
            release_date = a.get("release_date", "")

            tracks = []
            results = a.get("tracks", {})
            raw_items = results.get("items", [])
            while results.get("next"):
                results = sp.next(results)
                raw_items.extend(results.get("items", []))

            total = len(raw_items)
            for idx, t in enumerate(raw_items, 1):
                if not isinstance(t, dict):
                    continue
                t_name = t.get("name") or f"Track {idx}"
                t_artists = [
                    a.get("name")
                    for a in t.get("artists", [])
                    if isinstance(a, dict) and a.get("name")
                ] or artists
                t_dur = (t.get("duration_ms", 0)) / 1000.0

                tracks.append(
                    TrackMetadata(
                        title=t_name,
                        artists=t_artists,
                        album=title,
                        album_artist=author,
                        duration_seconds=t_dur,
                        track_number=idx,
                        total_tracks=total,
                        release_year=normalize_release_year(release_date),
                        cover_url=cover_url,
                        source_url=t.get("external_urls", {}).get(
                            "spotify", original_url
                        ),
                        source_id=t.get("id"),
                        source_provider="spotify",
                    )
                )

            return PlaylistInfo(
                title=title,
                author=author,
                cover_url=cover_url,
                tracks=tracks,
                source_url=original_url,
                source_type="spotify_album",
            )

        elif entity_type == "artist":
            top = sp.artist_top_tracks(entity_id)
            artist = sp.artist(entity_id)
            artist_name = artist.get("name", "Artist")
            images = artist.get("images", [])
            cover_url = images[0].get("url") if images else None

            raw_tracks = top.get("tracks", [])
            tracks = []
            total = len(raw_tracks)
            for idx, t in enumerate(raw_tracks, 1):
                t_name = t.get("name") or f"Track {idx}"
                t_artists = [
                    a.get("name")
                    for a in t.get("artists", [])
                    if isinstance(a, dict) and a.get("name")
                ]
                album_obj = t.get("album") or {}
                t_album = album_obj.get("name") or "Top Tracks"
                t_dur = (t.get("duration_ms", 0)) / 1000.0
                t_imgs = album_obj.get("images", [])
                t_cover = t_imgs[0].get("url") if t_imgs else cover_url

                tracks.append(
                    TrackMetadata(
                        title=t_name,
                        artists=t_artists,
                        album=t_album,
                        album_artist=artist_name,
                        duration_seconds=t_dur,
                        track_number=idx,
                        total_tracks=total,
                        cover_url=t_cover,
                        source_url=t.get("external_urls", {}).get(
                            "spotify", original_url
                        ),
                        source_id=t.get("id"),
                        source_provider="spotify",
                    )
                )

            return PlaylistInfo(
                title=f"{artist_name} - Top Tracks",
                author=artist_name,
                cover_url=cover_url,
                tracks=tracks,
                source_url=original_url,
                source_type="spotify_artist",
            )

        raise ValueError(f"Unknown entity type: {entity_type}")


class SpotifyProvider:
    """Catalog-provider adapter around :class:`SpotifyExtractor`."""

    name = "spotify"

    def can_handle_url(self, url: str) -> bool:
        return SpotifyExtractor.is_spotify_url(url)

    @staticmethod
    def _credentials(ctx: RequestContext | None) -> tuple[str, str]:
        if ctx is None:
            return "", ""
        return (
            str(ctx.metadata.get("spotify_client_id") or ""),
            str(ctx.metadata.get("spotify_client_secret") or ""),
        )

    async def resolve_url(
        self, url: str, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        client_id, client_secret = self._credentials(ctx)
        key = provider_cache_key(
            "resolve", self.name, url, bool(client_id and client_secret), ctx=ctx
        )

        async def load() -> dict:
            playlist = await run_blocking(
                SpotifyExtractor.get_metadata,
                url,
                client_id=client_id,
                client_secret=client_secret,
                ctx=ctx,
            )
            return playlist_to_dict(playlist)

        data = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return playlist_from_dict(data)

    async def search(
        self, query: str, limit: int, ctx: RequestContext | None = None
    ) -> PlaylistInfo:
        key = provider_cache_key("search", self.name, query, int(limit), ctx=ctx)

        async def load() -> dict:
            items = await SpotifyCatalog.search_tracks_async(
                query, limit=limit, ctx=ctx
            )
            tracks = SpotifyExtractor._tracks_from_search(query, items, limit)
            if not tracks:
                raise RuntimeError(f"No Spotify results found for query: '{query}'")
            first = tracks[0]
            playlist = PlaylistInfo(
                title=query,
                author=first.artists[0] if first.artists else "Spotify",
                cover_url=first.cover_url,
                tracks=tracks,
                source_url=(
                    f"https://open.spotify.com/search/{urllib.parse.quote(query)}"
                ),
                source_type="spotify_search",
            )
            return playlist_to_dict(playlist)

        data = await cached_provider_value(key, load, ttl=SEARCH_TTL)
        return playlist_from_dict(data)


__all__ = ["SpotifyCatalog", "SpotifyExtractor", "SpotifyProvider"]
