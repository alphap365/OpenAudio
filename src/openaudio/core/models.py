"""Silent 1.x compatibility shim for domain models.

Import from :mod:`openaudio.domain.models` or :mod:`openaudio.api` for new code.
"""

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
    "DownloadOptions",
    "DownloadProgress",
    "PlaylistInfo",
    "TrackMetadata",
    "TrackStatus",
    "is_missing_album",
    "normalize_release_year",
]
