"""Provider protocol definitions for catalog and audio-source adapters."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from openaudio.domain.models import Candidate, PlaylistInfo, TrackMetadata

if TYPE_CHECKING:
    from openaudio.app.cancellation import CancellationToken


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Per-request metadata passed to provider implementations."""

    request_id: str = ""
    timeout: float | None = None
    credential_mode: str = "anonymous"
    cancellation: CancellationToken | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)


@runtime_checkable
class CatalogProvider(Protocol):
    """Resolve URLs or search queries into playlists using a catalog."""

    name: str

    def can_handle_url(self, url: str) -> bool:
        ...

    async def resolve_url(
        self, url: str, ctx: RequestContext
    ) -> PlaylistInfo:
        ...

    async def search(
        self, query: str, limit: int, ctx: RequestContext
    ) -> PlaylistInfo:
        ...


@runtime_checkable
class AudioSource(Protocol):
    """Find downloadable or streamable audio candidates for a track."""

    name: str

    async def find_candidates(
        self, track: TrackMetadata, ctx: RequestContext
    ) -> list[Candidate]:
        ...
