from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from threading import Event
from typing import List, Optional

PLACEHOLDER_ALBUMS = frozenset(
    {"", "single", "unknown album", "unknown", "n/a", "none"}
)


def is_missing_album(album: Optional[str]) -> bool:
    """True when an album value is really a placeholder rather than a name."""

    return not album or str(album).strip().casefold() in PLACEHOLDER_ALBUMS


def normalize_release_year(value: object) -> Optional[str]:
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
    artists: List[str] = field(default_factory=list)
    album: str = "Unknown Album"
    album_artist: str = ""
    duration_seconds: float = 0.0
    track_number: int = 1
    total_tracks: int = 1
    disc_number: int = 1
    release_year: Optional[str] = None
    isrc: Optional[str] = None
    genre: Optional[str] = None
    cover_url: Optional[str] = None
    lyrics: Optional[str] = None
    source_url: Optional[str] = None
    source_id: Optional[str] = None
    source_provider: str = "unknown"
    youtube_id: Optional[str] = None
    youtube_url: Optional[str] = None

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

    def __post_init__(self):
        if not self.album_artist and self.artists:
            self.album_artist = self.artists[0]

@dataclass
class PlaylistInfo:
    title: str
    author: str = "Unknown"
    description: str = ""
    cover_url: Optional[str] = None
    tracks: List[TrackMetadata] = field(default_factory=list)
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
    cookie_file: Optional[Path] = None
    archive_file: Optional[Path] = None
    save_m3u: bool = False
    cancel_event: Optional[Event] = field(default=None, repr=False, compare=False)
    pause_event: Optional[Event] = field(default=None, repr=False, compare=False)

    @staticmethod
    def _normalized_bitrate(value: str, default: str) -> str:
        text = str(value or "").strip().lower()
        if text.endswith("k"):
            text = text[:-1]
        return f"{text}k" if text.isdigit() else default

    def get_audio_quality_args(self) -> List[str]:
        fmt = self.format.lower()
        if fmt == "mp3":
            br = self._normalized_bitrate(self.bitrate, "320k")
            return ["-c:a", "libmp3lame", "-b:a", br]
        elif fmt == "flac":
            return ["-c:a", "flac", "-compression_level", "5"]
        elif fmt == "wav":
            return ["-c:a", "pcm_s16le"]
        elif fmt == "opus":
            br = self._normalized_bitrate(self.bitrate, "160k")
            return ["-c:a", "libopus", "-b:a", br, "-vbr", "on"]
        elif fmt == "m4a":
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
    error_message: Optional[str] = None
    output_path: Optional[Path] = None
