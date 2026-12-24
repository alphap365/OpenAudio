from __future__ import annotations

import asyncio
from dataclasses import FrozenInstanceError

import pytest

from openaudio.domain.models import Candidate, PlaylistInfo, TrackMetadata
from openaudio.providers import (
    AudioSource,
    CatalogProvider,
    ProviderRegistry,
    RequestContext,
    default_registry,
)


class AsyncCatalog:
    name = "catalog"

    def can_handle_url(self, url: str) -> bool:
        return url.startswith("https://catalog.test/")

    async def resolve_url(
        self, url: str, ctx: RequestContext
    ) -> PlaylistInfo:
        return PlaylistInfo(
            title=ctx.request_id or url,
            tracks=[TrackMetadata(title="Resolved", source_url=url)],
        )

    async def search(
        self, query: str, limit: int, ctx: RequestContext
    ) -> PlaylistInfo:
        return PlaylistInfo(title=query, tracks=[])


class AsyncSource:
    name = "audio"

    async def find_candidates(
        self, track: TrackMetadata, ctx: RequestContext
    ) -> list[Candidate]:
        return [
            Candidate(
                url=f"https://audio.test/{track.title}",
                title=track.title,
                provider=self.name,
                confidence=0.9,
            )
        ]


def test_provider_protocols_accept_async_implementations():
    provider = AsyncCatalog()
    source = AsyncSource()

    assert isinstance(provider, CatalogProvider)
    assert isinstance(source, AudioSource)
    upload = AsyncCatalog()
    upload.name = "upload"

    resolved = asyncio.run(
        upload.resolve_url(
            "https://catalog.test/playlist/1",
            RequestContext(request_id="req-1"),
        )
    )
    candidates = asyncio.run(
        source.find_candidates(
            TrackMetadata(title="Song"), RequestContext()
        )
    )
    searched = asyncio.run(
        upload.search("hello", 5, RequestContext())
    )

    assert resolved.title == "req-1"
    assert resolved.tracks[0].title == "Resolved"
    assert searched.title == "hello"
    assert candidates[0].url == "https://audio.test/Song"
    assert candidates[0].confidence == 0.9


def test_request_context_is_frozen_and_defaults_to_anonymous():
    ctx = RequestContext()

    assert ctx.request_id == ""
    assert ctx.timeout is None
    assert ctx.credential_mode == "anonymous"
    assert ctx.cancellation is None
    assert dict(ctx.metadata) == {}
    with pytest.raises(FrozenInstanceError):
        ctx.timeout = 1.0  # type: ignore[misc]


def test_registry_registers_finds_and_replaces_providers():
    registry = ProviderRegistry()
    catalog = AsyncCatalog()
    source = AsyncSource()

    registry.register_catalog(catalog)
    registry.register_audio_source(source)

    assert len(registry) == 2
    assert registry.catalog("catalog") is catalog
    assert registry.audio_source("audio") is source
    assert registry.catalog_for_url("https://catalog.test/x") is catalog
    assert registry.catalog_for_url("https://other.test/x") is None
    assert registry.catalogs() == (catalog,)
    assert registry.audio_sources() == (source,)

    replacement = AsyncCatalog()
    with pytest.raises(ValueError, match="already registered"):
        registry.register_catalog(replacement)
    registry.register_catalog(replacement, replace=True)
    assert registry.catalog("catalog") is replacement

    with pytest.raises(ValueError, match="non-empty name"):
        registry.register_audio_source(type("Unnamed", (), {"name": " "})())  # type: ignore[arg-type]

    assert registry.unregister_catalog("catalog") is True
    assert registry.unregister_catalog("catalog") is False
    assert registry.unregister_audio_source("audio") is True
    assert registry.unregister_audio_source("audio") is False
    registry.clear()
    assert len(registry) == 0


def test_registry_skips_provider_that_raises_while_matching_url():
    class Broken:
        name = "broken"

        def can_handle_url(self, url: str) -> bool:
            raise RuntimeError("bad matcher")

    class Good:
        name = "good"

        def can_handle_url(self, url: str) -> bool:
            return True

    registry = ProviderRegistry()
    registry.register_catalog(Broken())  # type: ignore[arg-type]
    registry.register_catalog(Good())  # type: ignore[arg-type]

    assert registry.catalog_for_url("https://example.test").name == "good"
    assert isinstance(default_registry, ProviderRegistry)
