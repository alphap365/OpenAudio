from __future__ import annotations

import logging
import re
from pathlib import Path

import requests
from rapidfuzz import fuzz

from openaudio.domain.models import TrackMetadata
from openaudio.providers.cache import LYRICS_TTL, get_provider_cache, provider_cache_key

logger = logging.getLogger(__name__)

_LRC_TIME_TAG = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_LRC_OFFSET_TAG = re.compile(r"\[offset:\s*([+-]?\d+)\]", re.IGNORECASE)
_NOISE_TITLE_RE = re.compile(
    r"[\(\[]\s*(?:official\s*(?:audio|video|music\s*video|lyric\s*video|hd|4k)?|"
    r"lyrics?|audio|visuali[sz]er|music\s*video|video|hd|4k)\s*[\)\]]",
    re.IGNORECASE,
)
_NON_WORD_RE = re.compile(r"[^\w\s]+", re.UNICODE)
_UNKNOWN_ARTISTS = {"", "unknown", "unknown artist", "various artists"}
_UNKNOWN_ARTIST_KEYS = {value.replace(" ", "") for value in _UNKNOWN_ARTISTS}


class LyricsFetcher:
    API_URL = "https://lrclib.net/api/get"
    SEARCH_URL = "https://lrclib.net/api/search"
    USER_AGENT = "OpenAudio/1.0 (https://github.com/alphap365/openaudio)"

    @classmethod
    def parse_lrc(cls, lrc_content: str | None) -> list[tuple[float, str]]:
        """Parse synced LRC content into sorted (timestamp, text) pairs."""
        if not lrc_content:
            return []

        offset_seconds = 0.0
        offset_match = _LRC_OFFSET_TAG.search(lrc_content)
        if offset_match:
            try:
                offset_seconds = int(offset_match.group(1)) / 1000.0
            except ValueError:
                pass

        entries: list[tuple[float, str]] = []
        for raw_line in lrc_content.splitlines():
            time_matches = list(_LRC_TIME_TAG.finditer(raw_line))
            if not time_matches:
                continue

            text = raw_line[time_matches[-1].end() :].strip()
            if not text:
                continue

            for match in time_matches:
                minutes = int(match.group(1))
                seconds = int(match.group(2))
                fraction = match.group(3)
                fraction_seconds = (
                    int(fraction) / (10 ** len(fraction)) if fraction else 0.0
                )
                timestamp = minutes * 60 + seconds + fraction_seconds
                entries.append((max(0.0, timestamp + offset_seconds), text))

        entries.sort(key=lambda entry: entry[0])
        return entries

    @classmethod
    def _cache_key(cls, track: TrackMetadata) -> str:
        duration = (
            str(round(track.duration_seconds)) if track.duration_seconds > 0 else ""
        )
        return provider_cache_key(
            "lyrics",
            "lrclib",
            " ".join((track.title or "").split()).casefold(),
            " ".join((track.primary_artist or "").split()).casefold(),
            " ".join((track.album or "").split()).casefold(),
            duration,
        )

    @classmethod
    def fetch_lyrics(cls, track: TrackMetadata) -> tuple[str | None, str | None]:
        cache_key = cls._cache_key(track)
        try:
            cached = get_provider_cache().get(cache_key)
        except Exception:
            cached = None
        if isinstance(cached, (list, tuple)) and len(cached) == 2:
            plain_cached, synced_cached = cached
            if plain_cached or synced_cached:
                return plain_cached, synced_cached

        plain, synced = cls._fetch_lyrics_uncached(track)
        if plain or synced:
            try:
                get_provider_cache().set(cache_key, [plain, synced], ttl=LYRICS_TTL)
            except Exception:
                logger.debug("Could not cache lyrics", exc_info=True)
        return plain, synced

    @classmethod
    def _fetch_lyrics_uncached(
        cls, track: TrackMetadata
    ) -> tuple[str | None, str | None]:
        params = {
            "track_name": track.title,
            "artist_name": track.primary_artist,
        }
        if track.album and track.album != "Single" and track.album != "Unknown Album":
            params["album_name"] = track.album
        if track.duration_seconds > 0:
            params["duration"] = str(round(track.duration_seconds))

        headers = {"User-Agent": cls.USER_AGENT}

        try:
            resp = requests.get(cls.API_URL, params=params, headers=headers, timeout=6)
            if resp.status_code == 200:
                data = resp.json()
                plain = data.get("plainLyrics")
                synced = data.get("syncedLyrics")
                if plain or synced:
                    return plain, synced
        except Exception:
            pass

        # The exact endpoint is very strict about artist/album/duration spelling.
        # Fall back to search, which finds the same track under variants such as
        # "Karan Aujla & MXRCI" / "... - EP".
        return cls._search_lyrics(track)

    @classmethod
    def _search_lyrics(cls, track: TrackMetadata) -> tuple[str | None, str | None]:
        headers = {"User-Agent": cls.USER_AGENT}
        chosen: tuple[float, float, float, str | None, str | None] | None = None

        for params in cls._search_queries(track):
            try:
                resp = requests.get(
                    cls.SEARCH_URL, params=params, headers=headers, timeout=6
                )
            except Exception:
                continue
            if resp.status_code != 200:
                continue
            data = resp.json()
            if not isinstance(data, list):
                continue

            for item in data:
                plain = item.get("plainLyrics")
                synced = item.get("syncedLyrics")
                if not (plain or synced):
                    continue
                scored = cls._score_search_result(track, item)
                if scored is None:
                    continue
                score, title_ratio, artist_ratio = scored
                candidate = (score, title_ratio, artist_ratio, plain, synced)
                if chosen is None or candidate[:3] > chosen[:3]:
                    chosen = candidate

            if chosen is not None:
                break

        if chosen is None:
            return None, None
        return chosen[3], chosen[4]

    @classmethod
    def _search_queries(cls, track: TrackMetadata) -> list[dict[str, str]]:
        artist = (track.primary_artist or "").strip()
        if artist.casefold() in _UNKNOWN_ARTISTS:
            artist = ""

        search_title = cls._search_title(track) or (track.title or "").strip()
        cleaned_title = cls._clean_title(track.title) or (track.title or "").strip()
        original_title = (track.title or "").strip()

        titles = []
        for title in (search_title, cleaned_title, original_title):
            if title and title not in titles:
                titles.append(title)

        queries: list[dict[str, str]] = []
        for title in titles:
            params = {"track_name": title}
            if artist:
                params["artist_name"] = artist
            queries.append(params)
        if artist:
            for title in titles:
                params = {"track_name": title}
                if params not in queries:
                    queries.append(params)
        return queries

    @classmethod
    def _score_search_result(
        cls, track: TrackMetadata, item: dict
    ) -> tuple[float, float, float] | None:
        target_title = cls._normalize(cls._search_title(track) or track.title)
        target_artist = cls._normalize(track.primary_artist)
        if target_artist.replace(" ", "") in _UNKNOWN_ARTIST_KEYS:
            target_artist = ""

        item_title = cls._normalize(item.get("trackName"))
        item_artist = cls._normalize(item.get("artistName"))
        if not target_title or not item_title:
            return None

        title_ratio = fuzz.token_set_ratio(target_title, item_title)
        artist_ratio = (
            fuzz.token_set_ratio(target_artist, item_artist) if target_artist else 100.0
        )
        if title_ratio < 60 or (target_artist and artist_ratio < 50):
            return None

        score = title_ratio * 0.55 + artist_ratio * 0.30
        if item.get("syncedLyrics"):
            score += 20
        if track.duration_seconds > 0 and item.get("duration"):
            try:
                diff = abs(track.duration_seconds - float(item["duration"]))
            except (TypeError, ValueError):
                diff = None
            if diff is not None:
                if diff <= 2:
                    score += 25
                elif diff <= 5:
                    score += 15
                elif diff <= 10:
                    score += 5
                elif diff > 30:
                    score -= 25
        return score, title_ratio, artist_ratio

    @staticmethod
    def _clean_title(title: str | None) -> str:
        cleaned = _NOISE_TITLE_RE.sub(" ", title or "")
        return " ".join(cleaned.split()).strip(" -|–—:")

    @classmethod
    def _search_title(cls, track: TrackMetadata) -> str:
        title = cls._clean_title(track.title)
        artist = (track.primary_artist or "").strip()
        if not title or not artist or artist.casefold() in _UNKNOWN_ARTISTS:
            return title

        index = title.casefold().find(artist.casefold())
        if index == 0:
            remainder = title[len(artist) :].strip(" -|–—:")
            return remainder or title
        if index > 0:
            return title[:index].strip(" -|–—:")
        return title

    @staticmethod
    def _normalize(value: str | None) -> str:
        text = _NON_WORD_RE.sub(" ", (value or "").casefold())
        return " ".join(text.split())

    @classmethod
    def save_lrc_file(cls, lrc_content: str, audio_file_path: Path) -> Path | None:
        if not lrc_content or not audio_file_path:
            return None
        lrc_path = audio_file_path.with_suffix(".lrc")
        try:
            with open(lrc_path, "w", encoding="utf-8") as f:  # noqa: PTH123
                f.write(lrc_content)
            return lrc_path
        except Exception:
            return None
