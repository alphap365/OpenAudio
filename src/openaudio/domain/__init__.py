"""Pure domain models, errors, and rules (no UI or I/O imports at module scope)."""

from openaudio.domain.errors import (
    ConfigurationError,
    DownloadError,
    InputError,
    LibraryError,
    MatchError,
    NetworkError,
    OpenAudioError,
    PlaybackError,
    ProviderError,
)

__all__ = [
    "ConfigurationError",
    "DownloadError",
    "InputError",
    "LibraryError",
    "MatchError",
    "NetworkError",
    "OpenAudioError",
    "PlaybackError",
    "ProviderError",
]
