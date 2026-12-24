"""Deterministic in-memory catalog provider for boundary tests."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from openaudio.core.models import PlaylistInfo, TrackMetadata


def _playlist_from_tracks(
    query: str, tracks: Iterable[TrackMetadata]
) -> PlaylistInfo:
    return PlaylistInfo(
        title=f"Results for {query}",
        author="Fake Catalog",
        tracks=list(tracks),
        source_url=f"fake://catalog/search?q={query}",
        source_type="fake",
    )


class FakeCatalogProvider:
    """A scriptable catalog implementing the provider boundary used by tests.

    ``results`` may map exact queries (or URLs) to playlists or track lists,
    or be omitted to return a deterministic single-track result for each query.
    """

    name = "fake"

    def __init__(
        self,
        results: Mapping[str, PlaylistInfo | Iterable[TrackMetadata]] | None = None,
        *,
        error: Exception | None = None,
        failures: Mapping[str, Exception] | None = None,
    ) -> None:
        self.results = dict(results or {})
        self.error = error
        self.failures = {
            key.casefold(): value for key, value in (failures or {}).items()
        }
        self.queries: list[str] = []
        self.urls: list[str] = []
        self.closed = False

    def _resolve(self, key: str, *, default: PlaylistInfo) -> PlaylistInfo:
        if self.error is not None:
            raise self.error
        failure = self.failures.get(key.casefold())
        if failure is not None:
            raise failure
        for candidate_key, value in self.results.items():
            if candidate_key.casefold() != key.casefold():
                continue
            if isinstance(value, PlaylistInfo):
                return value
            return _playlist_from_tracks(key, value)
        return default

    def search(self, query: str, *, limit: int = 10) -> PlaylistInfo:
        self.queries.append(query)
        default_tracks = [
            TrackMetadata(
                title=query.strip() or "Untitled",
                artists=["Fake Artist"],
                album="Fake Album",
                duration_seconds=180.0,
                source_provider=self.name,
            )
        ]
        playlist = self._resolve(
            query, default=_playlist_from_tracks(query, default_tracks)
        )
        if limit >= 0:
            playlist.tracks = playlist.tracks[:limit]
        return playlist

    def resolve_url(self, url: str) -> PlaylistInfo:
        self.urls.append(url)
        return self._resolve(
            url,
            default=_playlist_from_tracks(
                url,
                [
                    TrackMetadata(
                        title="Resolved URL Track",
                        artists=["Fake Artist"],
                        source_url=url,
                        source_provider=self.name,
                    )
                ],
            ),
        )

    def supports_url(self, url: str) -> bool:
        return str(url).startswith("fake://")

    def close(self) -> None:
        self.closed = True
