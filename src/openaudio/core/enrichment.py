from __future__ import annotations

import logging
import re
from typing import Any, List, Optional, Sequence, Tuple

from rapidfuzz import fuzz

from openaudio.core.models import (
    TrackMetadata,
    is_missing_album,
    normalize_release_year,
)
from openaudio.core.spotify import SpotifyCatalog, SpotifyExtractor

logger = logging.getLogger(__name__)

# Only require these qualifiers when the original title carries them. A studio
# match must never stand in for a live or remix version.
_VERSION_QUALIFIERS = ("live", "remix", "acoustic", "instrumental", "demo")
_UNKNOWN_ARTISTS = {"", "unknown", "unknown artist", "various artists"}


def _normalize(text: str) -> str:
    value = (text or "").casefold()
    value = re.sub(r"[\(\[]\s*(feat|ft|featuring)\.?[^\)\]]*[\)\]]", " ", value)
    value = re.sub(r"\b(feat|ft|featuring)\.?\s+.+$", " ", value)
    value = re.sub(r"[\(\[]", " ", value)
    value = re.sub(r"[\)\]]", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _qualifiers(text: str) -> set[str]:
    lowered = (text or "").casefold()
    return {
        qualifier
        for qualifier in _VERSION_QUALIFIERS
        if re.search(rf"\b{re.escape(qualifier)}\b", lowered)
    }


def _artist_similarity(target: Sequence[str], candidate: Sequence[str]) -> float:
    targets = [name for name in target if name and name.casefold() not in _UNKNOWN_ARTISTS]
    candidates = [
        name for name in candidate if name and name.casefold() not in _UNKNOWN_ARTISTS
    ]
    if not targets or not candidates:
        return 100.0
    return max(
        fuzz.token_set_ratio(a, b) for a in targets for b in candidates
    )


def _duration_score(target_seconds: float, candidate_seconds: float) -> float:
    if target_seconds <= 0 or candidate_seconds <= 0:
        return 100.0
    diff = abs(target_seconds - candidate_seconds)
    if diff <= 3:
        return 100.0
    if diff <= 5:
        return 90.0
    if diff <= 10:
        return 70.0
    if diff <= 20:
        return 40.0
    return 0.0


def _duration_seconds(item: dict) -> float:
    try:
        return float(item.get("duration_ms") or 0) / 1000.0
    except (TypeError, ValueError):
        return 0.0


def _album_object(item: dict) -> dict:
    album = item.get("album")
    return album if isinstance(album, dict) else {}


def _artist_names(values: Any) -> List[str]:
    return SpotifyExtractor._artist_names(values)


class MetadataEnricher:
    """Fill missing track metadata from the complementary catalog.

    YTMusic and yt-dlp are good at finding audio but often lack album, release
    year, track numbers or high-resolution covers. Spotify supplies those, so
    this layer only fills blanks and placeholders and never overwrites values
    the discovery source already provided.
    """

    MIN_SCORE = 70.0
    SEARCH_LIMIT = 20

    @classmethod
    def needs_enrichment(cls, track: TrackMetadata, deep: bool = True) -> bool:
        core_missing = (
            is_missing_album(track.album)
            or not track.cover_url
            or not track.artists
            or any(
                not name or name.casefold() in _UNKNOWN_ARTISTS
                for name in track.artists
            )
            or track.duration_seconds <= 0
        )
        if core_missing:
            return True
        if not deep:
            return False
        return not track.release_year or not track.isrc

    @classmethod
    def enrich(
        cls,
        track: TrackMetadata,
        enabled: bool = True,
        deep: bool = True,
    ) -> bool:
        if not enabled:
            return False
        if not cls.needs_enrichment(track, deep=deep):
            return False
        if track.source_provider == "spotify":
            return cls._enrich_spotify(track)

        query = cls._query(track)
        if not query:
            return False

        try:
            items = SpotifyCatalog.search_tracks(query, limit=cls.SEARCH_LIMIT)
        except Exception:
            logger.debug(
                "Spotify metadata lookup failed for %s - %s",
                track.artist_str,
                track.title,
                exc_info=True,
            )
            return False

        candidate, score = cls._pick_best(track, items)
        if candidate is None or score < cls.MIN_SCORE:
            logger.debug(
                "No confident Spotify match for %s - %s (best %.1f)",
                track.artist_str,
                track.title,
                score,
            )
            return False

        candidate = cls._with_details(track, candidate)

        filled = cls._fill(track, candidate)
        if filled:
            logger.debug(
                "Filled %s for %s - %s from Spotify (score %.1f)",
                ", ".join(filled),
                track.artist_str,
                track.title,
                score,
            )
        return bool(filled)

    @classmethod
    def _query(cls, track: TrackMetadata) -> str:
        artist = track.primary_artist.strip()
        title = re.sub(r"\s*[\(\[].*?[\)\]]", "", track.title).strip()
        if not title:
            return ""
        if artist and artist.casefold() not in _UNKNOWN_ARTISTS:
            return f"{artist} {title}"
        return title

    @classmethod
    def _pick_best(
        cls, track: TrackMetadata, items: Sequence[dict]
    ) -> Tuple[Optional[dict], float]:
        target_title = _normalize(track.title)
        target_qualifiers = _qualifiers(track.title)
        best_item: Optional[dict] = None
        best_score = -1.0

        for item in items:
            candidate_title = item.get("name")
            if not isinstance(candidate_title, str) or not candidate_title.strip():
                continue

            candidate_qualifiers = _qualifiers(candidate_title)
            if target_qualifiers and not target_qualifiers.issubset(
                candidate_qualifiers
            ):
                continue

            title_score = fuzz.token_set_ratio(
                target_title, _normalize(candidate_title)
            )
            if title_score < 80:
                continue

            candidate_artists = _artist_names(item.get("artists"))
            artist_score = _artist_similarity(track.artists, candidate_artists)
            if track.artists and candidate_artists and artist_score < 70:
                continue

            candidate_duration = _duration_seconds(item)
            if (
                track.duration_seconds > 0
                and candidate_duration > 0
                and abs(track.duration_seconds - candidate_duration) > 15
            ):
                continue

            score = (
                title_score * 0.5
                + artist_score * 0.3
                + _duration_score(track.duration_seconds, candidate_duration) * 0.2
            )
            if score > best_score:
                best_item = item
                best_score = score

        return best_item, best_score

    @classmethod
    def _enrich_spotify(cls, track: TrackMetadata) -> bool:
        """Fill a Spotify search hit from its full track object.

        Search results omit album year and images. Fetching the cached track
        once is cheaper than issuing another search for data we already have.
        """

        track_id = track.source_id
        if not isinstance(track_id, str) or not track_id:
            return False
        try:
            details = SpotifyCatalog.track_details(track_id)
        except Exception:
            logger.debug(
                "Spotify track details failed for %s", track_id, exc_info=True
            )
            return False
        if not details:
            return False

        filled = cls._fill(track, details)
        if filled:
            logger.debug(
                "Filled %s for %s - %s from Spotify track details",
                ", ".join(filled),
                track.artist_str,
                track.title,
            )
        return bool(filled)

    @classmethod
    def _with_details(cls, track: TrackMetadata, candidate: dict) -> dict:
        """Merge the full Spotify track into a search hit when fields are short."""

        album = _album_object(candidate)
        external_ids = candidate.get("external_ids") or {}
        needs_details = any(
            (
                not normalize_release_year(track.release_year)
                and not album.get("release_date"),
                not track.cover_url
                and not (album.get("images") or candidate.get("images")),
                not track.isrc and not external_ids.get("isrc"),
            )
        )
        if not needs_details:
            return candidate

        track_id = candidate.get("id")
        if not isinstance(track_id, str) or not track_id:
            return candidate

        try:
            details = SpotifyCatalog.track_details(track_id)
        except Exception:
            logger.debug(
                "Spotify track details failed for %s", track_id, exc_info=True
            )
            return candidate

        if not details:
            return candidate

        return SpotifyCatalog.merge_track_details(candidate, details)

    @classmethod
    def _fill(cls, track: TrackMetadata, candidate: dict) -> List[str]:
        album = _album_object(candidate)
        filled: List[str] = []

        if is_missing_album(track.album):
            album_name = album.get("name")
            if album_name:
                track.album = str(album_name)
                filled.append("album")

        if not normalize_release_year(track.release_year):
            release_year = normalize_release_year(album.get("release_date"))
            if release_year:
                track.release_year = release_year
                filled.append("release_year")

        if not track.cover_url:
            cover = SpotifyExtractor._first_image(
                album.get("images")
            ) or SpotifyExtractor._first_image(candidate.get("images"))
            if cover:
                track.cover_url = cover
                filled.append("cover")

        if not track.isrc:
            isrc = (candidate.get("external_ids") or {}).get("isrc")
            if isrc:
                track.isrc = str(isrc)
                filled.append("isrc")

        if not track.artists or all(
            not name or name.casefold() in _UNKNOWN_ARTISTS for name in track.artists
        ):
            names = _artist_names(candidate.get("artists"))
            if names:
                track.artists = names
                track.album_artist = names[0]
                filled.append("artists")

        if not track.album_artist or track.album_artist.casefold() in _UNKNOWN_ARTISTS:
            album_artists = _artist_names(album.get("artists"))
            if album_artists:
                track.album_artist = album_artists[0]
                filled.append("album_artist")

        if track.duration_seconds <= 0:
            duration = _duration_seconds(candidate)
            if duration > 0:
                track.duration_seconds = duration
                filled.append("duration")

        if track.track_number <= 0:
            track_number = candidate.get("track_number")
            if track_number:
                track.track_number = int(track_number)
                filled.append("track_number")

        if track.total_tracks <= 0:
            track.total_tracks = 1
            filled.append("total_tracks")

        return filled
