"""Documented public Python surface for OpenAudio.

New integrations should import models, provider protocols, application job
primitives, and infrastructure adapters from here instead of reaching into
legacy ``openaudio.core.*`` modules. The older modules remain available as
silent compatibility shims throughout the 1.1.x line.
"""

from __future__ import annotations

from openaudio.app import (
    TERMINAL_JOB_STATES,
    CancellationToken,
    Event,
    Job,
    JobEvent,
    JobQueue,
    JobState,
    TrackProgress,
)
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
from openaudio.infrastructure.cache import (
    DiskCache,
    MemoryCache,
    TieredCache,
    cache_key,
    content_digest,
    make_cache_key,
)
from openaudio.infrastructure.http import (
    DEFAULT_USER_AGENT,
    CookieRecord,
    HttpClient,
    HttpClientConfig,
    parse_netscape_cookies,
    parse_retry_after,
)
from openaudio.providers import (
    AudioSource,
    CatalogProvider,
    ProviderRegistry,
    RequestContext,
    default_registry,
)

__all__ = [
    "DEFAULT_USER_AGENT",
    "PLACEHOLDER_ALBUMS",
    "TERMINAL_JOB_STATES",
    "AudioSource",
    "Candidate",
    "CancellationToken",
    "CatalogProvider",
    "ConfigurationError",
    "CookieRecord",
    "DiskCache",
    "DownloadError",
    "DownloadOptions",
    "DownloadProgress",
    "Event",
    "HttpClient",
    "HttpClientConfig",
    "InputError",
    "Job",
    "JobEvent",
    "JobQueue",
    "JobState",
    "LibraryError",
    "MatchError",
    "MemoryCache",
    "NetworkError",
    "OpenAudioError",
    "OperationCancelled",
    "PlaybackError",
    "PlaylistInfo",
    "ProviderError",
    "ProviderRegistry",
    "RequestContext",
    "TieredCache",
    "TrackMetadata",
    "TrackProgress",
    "TrackStatus",
    "cache_key",
    "content_digest",
    "default_registry",
    "is_missing_album",
    "make_cache_key",
    "normalize_release_year",
    "parse_netscape_cookies",
    "parse_retry_after",
]
