import logging
import re
from pathlib import Path
from typing import Any, ClassVar

import yt_dlp
from rapidfuzz import fuzz

from openaudio.core.ytdlp_utils import cookie_options
from openaudio.domain.models import TrackMetadata, is_missing_album
from openaudio.providers.youtube import YouTubeExtractor
from openaudio.providers.ytmusic import YTMusicResolver

# Keep a stable reference for scoring fallbacks. Tests and callers may replace
# the `YTMusicResolver` name, but the scoring implementation itself is constant.
_YTMusicResolverImpl = YTMusicResolver

logger = logging.getLogger(__name__)


class AudioMatcher:
    YDL_EXTRACTOR_ARGS: ClassVar[dict[str, Any]] = {
        "youtube": {
            # Current yt-dlp processes clients left to right; keep web last so
            # it is never the first player response requested.
            "player_client": ["android_music", "android", "mweb", "web"],
        }
    }

    # A catalog result at or above this score is trusted enough to skip the
    # slower yt-dlp discovery pass. Below it, the legacy search still runs so
    # obscure or loosely matched tracks keep their fallback candidates.
    HIGH_CONFIDENCE_SCORE = 82.0
    FALLBACK_SEARCH_LIMIT = 3

    @classmethod
    def get_ranked_candidates(
        cls,
        track: TrackMetadata,
        exclude_ids: set[str] | None = None,
        cookie_file: Path | str | None = None,
    ) -> list[tuple[str, float]]:
        excluded = exclude_ids or set()

        # A URL from an explicit link, a YTMusic recording lookup, or a yt-dlp
        # search result is authoritative. Use it immediately instead of running
        # catalog discovery again, which used to waste ~16s per track.
        if track.youtube_url and track.source_provider in (
            "youtube",
            "ytmusic",
            "search",
        ):
            vid = track.youtube_id or YouTubeExtractor.parse_video_id(track.youtube_url)
            if vid and vid not in excluded:
                return [(track.youtube_url, 100.0)]

        return cls._discover_candidates(track, set(excluded), cookie_file)

    @classmethod
    def get_fallback_candidates(
        cls,
        track: TrackMetadata,
        exclude_ids: set[str] | None = None,
        cookie_file: Path | str | None = None,
    ) -> list[tuple[str, float]]:
        """Discover replacement sources after an authoritative URL failed."""

        return cls._discover_candidates(track, set(exclude_ids or set()), cookie_file)

    @classmethod
    def _discover_candidates(
        cls,
        track: TrackMetadata,
        excluded: set[str],
        cookie_file: Path | str | None = None,
    ) -> list[tuple[str, float]]:
        candidates: dict[str, float] = {}

        # Prefer YTMusic for music-native recording/source discovery. Keep the
        # existing yt-dlp search below as a compatibility/fallback path.
        try:
            resolver = YTMusicResolver()
            canonical = resolver.resolve_song(track)
            if not track.duration_seconds and canonical.duration_seconds:
                track.duration_seconds = canonical.duration_seconds
            if not track.artists and canonical.artists:
                track.artists = canonical.artists
            if is_missing_album(track.album) and canonical.album:
                track.album = canonical.album
            canonical_thumbnail = getattr(canonical, "thumbnail", None)
            if not track.cover_url and canonical_thumbnail:
                track.cover_url = canonical_thumbnail

            confidence = cls._catalog_confidence(resolver, track, canonical)
            # The canonical recording's own video id is usually the best audio
            # source; it is generally an "ATV" track that the videos search
            # used by resolve_sources() does not return.
            canonical_id = getattr(canonical, "video_id", None)
            if canonical_id and canonical_id not in excluded:
                canonical_url = f"https://www.youtube.com/watch?v={canonical_id}"
                candidates[canonical_url] = max(
                    candidates.get(canonical_url, 0.0), confidence
                )

            # A strongly matched canonical recording already gives us a good
            # source. Only pay for the extra source search when confidence is
            # low or when there is no playable canonical video id.
            best_score = max(candidates.values(), default=0.0)
            if not canonical_id or best_score < cls.HIGH_CONFIDENCE_SCORE:
                for url, score in resolver.resolve_sources(track):
                    vid = YouTubeExtractor.parse_video_id(url)
                    if vid and vid not in excluded:
                        candidates[url] = max(candidates.get(url, 0.0), score)
        except Exception:
            # YTMusic is an enhancement, not a hard dependency. The legacy
            # yt-dlp search remains the fallback when it is unavailable or fails.
            logger.debug(
                "YTMusic resolution failed; using yt-dlp fallback", exc_info=True
            )

        # The yt-dlp fallback is only needed when the catalog could not provide
        # a high-confidence source.
        if max(candidates.values(), default=0.0) < cls.HIGH_CONFIDENCE_SCORE:
            cls._add_ytdlp_candidates(
                track, candidates, excluded, cookie_file=cookie_file
            )

        ranked = sorted(candidates.items(), key=lambda x: x[1], reverse=True)
        return ranked

    @staticmethod
    def _catalog_confidence(
        resolver: object, track: TrackMetadata, canonical: Any
    ) -> float:
        scorer = getattr(resolver, "score_song", None)
        if callable(scorer):
            try:
                return float(scorer(track, canonical))
            except Exception:
                logger.debug("Catalog confidence scoring failed", exc_info=True)
        try:
            return float(_YTMusicResolverImpl.score_song(track, canonical))
        except Exception:
            return 0.0

    @classmethod
    def _add_ytdlp_candidates(
        cls,
        track: TrackMetadata,
        candidates: dict[str, float],
        excluded: set[str],
        cookie_file: Path | str | None = None,
    ) -> None:
        clean_title = re.sub(r"\s*[\(\[].*?[\)\]]", "", track.title).strip()
        queries: list[str] = []
        seen: set[str] = set()
        for query in (
            f"ytsearch{cls.FALLBACK_SEARCH_LIMIT}:{track.primary_artist} - {clean_title} Official Audio",
            f"ytsearch{cls.FALLBACK_SEARCH_LIMIT}:{track.primary_artist} {clean_title} audio",
            f"ytsearch{cls.FALLBACK_SEARCH_LIMIT}:{clean_title} {track.primary_artist}",
            f"ytsearch{cls.FALLBACK_SEARCH_LIMIT}:{track.title} {track.primary_artist}",
        ):
            key = query.lower()
            if key not in seen:
                seen.add(key)
                queries.append(query)

        ydl_opts = {
            "extract_flat": True,
            "skip_download": True,
            "quiet": True,
            "no_warnings": True,
            "geo_bypass": True,
            "extractor_args": cls.YDL_EXTRACTOR_ARGS,
            **cookie_options(cookie_file),
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            for query in queries:
                try:
                    res = ydl.extract_info(query, download=False)
                except Exception:
                    continue

                if not res or "entries" not in res:
                    continue

                for entry in res.get("entries", []):
                    if not entry:
                        continue
                    video_id = entry.get("id")
                    if not video_id or video_id in excluded:
                        continue

                    url = entry.get("url") or ""
                    if not url.startswith("http"):
                        url = f"https://www.youtube.com/watch?v={video_id}"
                    score = cls._score_candidate(track, entry)
                    if url not in candidates or score > candidates[url]:
                        candidates[url] = score

                # Stop after the first query that already produced a trusted
                # match instead of always running every fallback query.
                if max(candidates.values(), default=0.0) >= cls.HIGH_CONFIDENCE_SCORE:
                    break

    @classmethod
    def match_track(
        cls,
        track: TrackMetadata,
        force_search: bool = False,
        exclude_ids: set[str] | None = None,
    ) -> tuple[str, float]:
        excluded = exclude_ids or set()
        if (
            not force_search
            and track.youtube_url
            and track.source_provider in ("youtube", "ytmusic")
        ):
            vid = track.youtube_id or YouTubeExtractor.parse_video_id(track.youtube_url)
            if vid and vid not in excluded:
                return track.youtube_url, 100.0

        candidates = cls.get_ranked_candidates(track, exclude_ids=excluded)
        if not candidates:
            raise RuntimeError(
                f"No active YouTube audio candidates found for '{track.artist_str} - {track.title}'"
            )

        best_url, best_score = candidates[0]
        track.youtube_url = best_url
        track.youtube_id = YouTubeExtractor.parse_video_id(best_url)

        return best_url, best_score

    @classmethod
    def _score_candidate(cls, target: TrackMetadata, candidate: dict) -> float:
        cand_title = candidate.get("title", "").lower()
        cand_channel = (
            candidate.get("uploader") or candidate.get("channel") or ""
        ).lower()
        cand_duration = float(candidate.get("duration", 0) or 0)

        target_title = target.title.lower()
        target_artist = target.primary_artist.lower()
        target_duration = target.duration_seconds

        score = 0.0

        cleaned_cand_title = re.sub(
            r"[\(\[](official\s*(audio|video|music\s*video|lyric\s*video|hd|4k)?|lyrics|audio)[\)\]]",
            "",
            cand_title,
            flags=re.IGNORECASE,
        ).strip()

        title_ratio = fuzz.token_set_ratio(target_title, cleaned_cand_title)
        score += (title_ratio / 100.0) * 45.0

        artist_in_channel = fuzz.partial_ratio(target_artist, cand_channel) >= 70
        artist_in_title = fuzz.partial_ratio(target_artist, cand_title) >= 70
        if artist_in_channel or artist_in_title:
            score += 25.0
        else:
            for extra_art in target.artists[1:]:
                if (
                    fuzz.partial_ratio(extra_art.lower(), cand_title) >= 70
                    or fuzz.partial_ratio(extra_art.lower(), cand_channel) >= 70
                ):
                    score += 15.0
                    break

        if target_duration > 0 and cand_duration > 0:
            diff = abs(target_duration - cand_duration)
            if diff <= 4.0:
                score += 20.0
            elif diff <= 8.0:
                score += 15.0
            elif diff <= 15.0:
                score += 5.0
            elif diff <= 30.0:
                score -= 15.0
            else:
                score -= 40.0
        else:
            score += 10.0

        if cand_channel.endswith("- topic"):
            score += 10.0
        elif (
            "official audio" in cand_title
            or "official lyric video" in cand_title
            or "official music video" in cand_title
        ):
            score += 6.0

        unwanted_keywords = [
            "cover",
            "karaoke",
            "live",
            "concert",
            "reaction",
            "slowed",
            "reverb",
            "8d audio",
            "1 hour",
            "10 hours",
            "extended mix",
            "tribute",
            "instrumental",
        ]

        for kw in unwanted_keywords:
            if kw in cand_title and kw not in target_title:
                if kw in ("cover", "karaoke", "reaction", "1 hour", "10 hours"):
                    score -= 40.0
                else:
                    score -= 20.0

        return max(0.0, min(100.0, score))
