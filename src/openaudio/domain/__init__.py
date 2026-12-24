"""Pure domain models, errors, and rules (no UI or I/O imports at module scope)."""

from openaudio.domain.errors import (
    ConfigurationError,
    DownloadError,
    InputError,
    LibraryError,
    MatchError,
    NetworkError,
    OpenAudioError,
    OperationCancelled,
    PlaybackError,
    ProviderError,
)
from openaudio.domain.models import (
    PLACEHOLDER_ALBUMS,
    Candidate,
    DownloadOptions,
    DownloadProgress,
    PlaylistInfo,
    TrackMetadata,
    TrackStatus,
    is_missing_album,
    normalize_release_year,
)

__all__ = [
    "PLACEHOLDER_ALBUMS",
    "Candidate",
    "ConfigurationError",
    "DownloadError",
    "DownloadOptions",
    "DownloadProgress",
    "InputError",
    "LibraryError",
    "MatchError",
    "NetworkError",
    "OpenAudioError",
    "OperationCancelled",
    "PlaybackError",
    "PlaylistInfo",
    "ProviderError",
    "TrackMetadata",
    "TrackStatus",
    "is_missing_album",
    "normalize_release_year",
]
