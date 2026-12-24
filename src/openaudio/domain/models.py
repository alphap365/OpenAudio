"""Pure domain models and value rules shared by every layer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from threading import Event
from typing import Any

PLACEHOLDER_ALBUMS = frozenset(
    {"", "single", "unknown album", "unknown", "n/a", "none"}
)


def is_missing_album(album: str | None) -> bool:
    """True when an album value is really a placeholder rather than a name."""

    return not album or str(album).strip().casefold() in PLACEHOLDER_ALBUMS


def normalize_release_year(value: object) -> str | None:
    """Extract a plausible four-digit year; reject Spotify's ``0000`` value."""

    text = str(value or "").strip()
    if len(text) < 4:
        return None
    candidate = text[:4]
    if candidate.isascii() and candidate.isdigit() and 1000 <= int(candidate) <= 2999:
        return candidate
    return None


class TrackStatus(str, Enum):
    QUEUED = "queued"
    MATCHING = "matching"
    DOWNLOADING = "downloading"
    CONVERTING = "converting"
    TAGGING = "tagging"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass
class TrackMetadata:
    title: str
    artists: list[str] = field(default_factory=list)
    album: str = "Unknown Album"
    album_artist: str = ""
    duration_seconds: float = 0.0
    track_number: int = 1
    total_tracks: int = 1
    disc_number: int = 1
    release_year: str | None = None
    isrc: str | None = None
    genre: str | None = None
    cover_url: str | None = None
    lyrics: str | None = None
    source_url: str | None = None
    source_id: str | None = None
    source_provider: str = "unknown"
    youtube_id: str | None = None
    youtube_url: str | None = None

    @property
    def artist_str(self) -> str:
        if not self.artists:
            return "Unknown Artist"
        return ", ".join(self.artists)

    @property
    def primary_artist(self) -> str:
        if self.artists:
            return self.artists[0]
        return "Unknown Artist"

    def __post_init__(self) -> None:
        if not self.album_artist and self.artists:
            self.album_artist = self.artists[0]


@dataclass
class PlaylistInfo:
    title: str
    author: str = "Unknown"
    description: str = ""
    cover_url: str | None = None
    tracks: list[TrackMetadata] = field(default_factory=list)
    source_url: str = ""
    source_type: str = "playlist"

    @property
    def total_tracks(self) -> int:
        return len(self.tracks)


@dataclass
class DownloadOptions:
    format: str = "mp3"
    bitrate: str = "320k"
    output_dir: Path = field(default_factory=lambda: Path.cwd() / "Music")
    sequential_naming: bool = True
    naming_template: str = "{title}"
    fetch_lyrics: bool = True
    save_lrc: bool = False
    embed_cover: bool = True
    overwrite: bool = False
    fill_missing_metadata: bool = True
    max_retries: int = 3
    rate_limit_delay: float = 1.2
    mobile_mode: bool = False
    concurrent_downloads: int = 3
    quiet: bool = False
    cookie_file: Path | None = None
    archive_file: Path | None = None
    save_m3u: bool = False
    cancel_event: Event | None = field(default=None, repr=False, compare=False)
    pause_event: Event | None = field(default=None, repr=False, compare=False)
    prefetch_candidates: bool = False

    @staticmethod
    def _normalized_bitrate(value: str, default: str) -> str:
        text = str(value or "").strip().lower()
        if text.endswith("k"):
            text = text[:-1]
        return f"{text}k" if text.isdigit() else default

    def get_audio_quality_args(self) -> list[str]:
        fmt = self.format.lower()
        if fmt == "mp3":
            br = self._normalized_bitrate(self.bitrate, "320k")
            return ["-c:a", "libmp3lame", "-b:a", br]
        if fmt == "flac":
            return ["-c:a", "flac", "-compression_level", "5"]
        if fmt == "wav":
            return ["-c:a", "pcm_s16le"]
        if fmt == "opus":
            br = self._normalized_bitrate(self.bitrate, "160k")
            return ["-c:a", "libopus", "-b:a", br, "-vbr", "on"]
        if fmt == "m4a":
            br = self._normalized_bitrate(self.bitrate, "256k")
            return ["-c:a", "aac", "-b:a", br]
        return ["-c:a", "libmp3lame", "-b:a", "320k"]


@dataclass
class DownloadProgress:
    current_track_idx: int = 0
    total_tracks: int = 0
    track_title: str = ""
    status: TrackStatus = TrackStatus.QUEUED
    download_percent: float = 0.0
    speed_str: str = ""
    eta_str: str = ""
    error_message: str | None = None
    output_path: Path | None = None


@dataclass(frozen=True, slots=True)
class Candidate:
    """An audio stream candidate returned by an ``AudioSource`` provider."""

    url: str
    title: str = ""
    provider: str = ""
    source_id: str | None = None
    duration_seconds: float | None = None
    confidence: float = 0.0
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @property
    def score(self) -> float:
        return self.confidence
