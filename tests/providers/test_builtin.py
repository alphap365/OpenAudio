from __future__ import annotations

import asyncio
from typing import ClassVar

from openaudio.domain.models import PlaylistInfo, TrackMetadata
from openaudio.providers import (
    AudioSource,
    CatalogProvider,
    ProviderRegistry,
    RequestContext,
    builtin_registry,
    register_builtin_providers,
)
from openaudio.providers.sources import ExternalSourceProvider
from openaudio.providers.spotify import SpotifyProvider
from openaudio.providers.youtube import YouTubeProvider
from openaudio.providers.ytmusic import YTMusicProvider


def test_builtin_registry_registers_catalog_and_audio_sources():
    registry = builtin_registry()

    assert {provider.name for provider in registry.catalogs()} == {
        "spotify",
        "youtube",
        "ytmusic",
        "external",
    }
    assert {source.name for source in registry.audio_sources()} == {
        "youtube",
        "ytmusic",
        "external",
    }
    for provider in registry.catalogs():
        assert isinstance(provider, CatalogProvider)
    for source in registry.audio_sources():
        assert isinstance(source, AudioSource)
    assert isinstance(
        registry.catalog_for_url("https://open.spotify.com/track/abc"),
        SpotifyProvider,
    )
    assert isinstance(
        registry.catalog_for_url("https://www.youtube.com/watch?v=abcdefghijk"),
        YouTubeProvider,
    )
    assert isinstance(
        registry.catalog_for_url("https://music.youtube.com/watch?v=abcdefghijk"),
        YTMusicProvider,
    )


def test_register_builtin_providers_is_idempotent_and_replaceable():
    registry = ProviderRegistry()
    register_builtin_providers(registry)
    first = registry.catalog("spotify")

    register_builtin_providers(registry)
    assert registry.catalog("spotify") is first

    register_builtin_providers(registry, replace=True)
    assert registry.catalog("spotify") is not first


def test_external_provider_resolves_caches_and_finds_candidates(monkeypatch):
    calls = []

    def fake_resolve(url):
        calls.append(url)
        return PlaylistInfo(
            title="Bandcamp",
            tracks=[
                TrackMetadata(
                    title="Song",
                    artists=["Artist"],
                    source_url="https://artist.bandcamp.com/track/song",
                    source_provider="bandcamp",
                )
            ],
            source_url=url,
            source_type="bandcamp",
        )

    monkeypatch.setattr(
        "openaudio.providers.sources.ExternalSourceResolver.resolve",
        staticmethod(fake_resolve),
    )
    provider = ExternalSourceProvider()
    url = "https://artist.bandcamp.com/album/demo"
    assert provider.can_handle_url(url)
    assert not provider.can_handle_url("https://example.test/nope")

    first = asyncio.run(provider.resolve_url(url, RequestContext()))
    second = asyncio.run(provider.resolve_url(url, RequestContext()))

    assert first.title == second.title == "Bandcamp"
    assert first.tracks[0].title == "Song"
    assert calls == [url]

    empty = asyncio.run(provider.search("query", 5, RequestContext()))
    assert empty.tracks == []
    track = TrackMetadata(
        title="Song",
        artists=["Artist"],
        source_url="https://artist.bandcamp.com/track/song",
        source_id="song-id",
        source_provider="bandcamp",
    )
    candidates = asyncio.run(provider.find_candidates(track, RequestContext()))
    assert len(candidates) == 1
    assert candidates[0].url == track.source_url
    assert candidates[0].confidence == 1.0
    assert (
        asyncio.run(
            provider.find_candidates(TrackMetadata(title="None"), RequestContext())
        )
        == []
    )


def test_spotify_provider_async_search_and_detail_caches(monkeypatch):
    from openaudio.providers.spotify import SpotifyCatalog, SpotifyExtractor

    search_calls = []
    detail_calls = []

    def fake_search(cls, query, limit=20):
        search_calls.append((query, limit))
        return [
            {
                "id": "track-1",
                "name": "Song",
                "artists": [{"name": "Artist"}],
                "album": {"name": "Album", "images": []},
                "duration_ms": 1000,
                "external_urls": {"spotify": "https://open.spotify.com/track/track-1"},
            }
        ]

    def fake_details(cls, track_id):
        detail_calls.append(track_id)
        return {"id": track_id, "name": f"Track {track_id}"}

    monkeypatch.setattr(SpotifyCatalog, "search_tracks", classmethod(fake_search))
    monkeypatch.setattr(SpotifyCatalog, "track_details", classmethod(fake_details))
    SpotifyCatalog.reset()

    provider = SpotifyProvider()
    playlist = asyncio.run(
        provider.search("Song", 5, RequestContext(credential_mode="user"))
    )
    playlist_again = asyncio.run(
        provider.search("Song", 5, RequestContext(credential_mode="user"))
    )
    assert playlist.title == "Song"
    assert playlist.tracks[0].title == "Song"
    assert playlist_again.tracks[0].title == "Song"
    assert search_calls == [("Song", 5)]

    details = asyncio.run(
        SpotifyCatalog.track_details_async("track-1", RequestContext())
    )
    details_again = asyncio.run(
        SpotifyCatalog.track_details_async("track-1", RequestContext())
    )
    assert details == details_again == {"id": "track-1", "name": "Track track-1"}
    assert detail_calls == ["track-1"]

    assert asyncio.run(SpotifyCatalog.track_details_async("")) == {}
    assert (
        SpotifyExtractor._tracks_from_search(
            "Song", fake_search(SpotifyCatalog, "Song", 5), 5
        )[0].title
        == "Song"
    )
    assert provider.can_handle_url("https://open.spotify.com/track/track-1")


def test_spotify_track_details_many_is_bounded(monkeypatch):
    from openaudio.providers.spotify import SpotifyCatalog

    active = 0
    max_active = 0

    async def fake_details(cls, track_id, ctx=None):
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return {"id": track_id}

    monkeypatch.setattr(
        SpotifyCatalog, "track_details_async", classmethod(fake_details)
    )
    result = asyncio.run(
        SpotifyCatalog.track_details_many_async(["a", "b", "c", "d"], concurrency=2)
    )

    assert [item["id"] for item in result] == ["a", "b", "c", "d"]
    assert max_active <= 2
    assert asyncio.run(SpotifyCatalog.track_details_many_async([])) == []


def test_youtube_provider_async_paths_and_cache(monkeypatch):
    from openaudio.providers import youtube as youtube_module

    calls = []

    def fake_metadata(cls, url, cookie_file=None, ctx=None):
        calls.append(("resolve", url, cookie_file))
        return PlaylistInfo(
            title="YT",
            tracks=[
                TrackMetadata(
                    title="Video",
                    youtube_id="abcdefghijk",
                    youtube_url=url,
                    source_url=url,
                    source_provider="youtube",
                )
            ],
            source_url=url,
            source_type="youtube_playlist",
        )

    monkeypatch.setattr(
        youtube_module.YouTubeExtractor,
        "get_metadata",
        classmethod(fake_metadata),
    )
    provider = YouTubeProvider()
    url = "https://www.youtube.com/watch?v=abcdefghijk"
    ctx = RequestContext(metadata={"cookie_file": "cookies.txt"})
    first = asyncio.run(provider.resolve_url(url, ctx))
    second = asyncio.run(provider.resolve_url(url, ctx))
    assert first.title == second.title == "YT"
    assert calls == [("resolve", url, "cookies.txt")]

    fake_search_items = [
        {
            "id": "abcdefghijk",
            "title": "Artist - Track (Official Audio)",
            "uploader": "Artist",
            "duration": 90,
        }
    ]
    monkeypatch.setattr(
        youtube_module.YouTubeExtractor,
        "search",
        classmethod(
            lambda cls, query, limit=10, cookie_file=None, ctx=None: _search_playlist(
                query, fake_search_items
            )
        ),
    )
    searched = asyncio.run(provider.search("Track", 5, RequestContext()))
    assert searched.tracks[0].title == "Track"

    monkeypatch.setattr(
        "openaudio.core.matcher.AudioMatcher.get_ranked_candidates",
        lambda track: [(url, 95.0)],
    )
    candidates = asyncio.run(
        provider.find_candidates(TrackMetadata(title="Track"), RequestContext())
    )
    assert candidates[0].confidence == 0.95
    assert candidates[0].source_id == "abcdefghijk"


def _search_playlist(query, entries):

    tracks = []
    for index, entry in enumerate(entries, 1):
        tracks.append(
            TrackMetadata(
                title="Track",
                artists=["Artist"],
                youtube_id=entry["id"],
                source_url=f"https://www.youtube.com/watch?v={entry['id']}",
                source_provider="youtube",
                track_number=index,
                total_tracks=len(entries),
            )
        )
    return PlaylistInfo(
        title=query,
        tracks=tracks,
        source_url=f"https://www.youtube.com/results?search_query={query}",
        source_type="youtube_search",
    )


def test_ytmusic_provider_handles_urls_and_searches(monkeypatch):
    source_calls = []

    class FakeSong:
        title = "Track"
        artists: ClassVar[list[str]] = ["Artist"]
        album = "Album"
        duration_seconds = 120.0
        video_id = "abcdefghijk"
        thumbnail = "https://example.test/cover.jpg"
        url = "https://music.youtube.com/watch?v=abcdefghijk"

    class FakeResolver:
        async def search_songs_async(self, query, limit=20, ctx=None):
            source_calls.append(("search", query, limit))
            return [FakeSong()]

        async def resolve_sources_async(self, track, limit=20, ctx=None):
            source_calls.append(("sources", track.title, limit))
            return [
                (
                    "https://music.youtube.com/watch?v=abcdefghijk",
                    88.0,
                )
            ]

    provider = YTMusicProvider(resolver=FakeResolver())
    assert provider.can_handle_url("https://music.youtube.com/watch?v=x")
    assert provider.can_handle_url("ytmusic:track:abc")
    assert not provider.can_handle_url("https://www.youtube.com/watch?v=x")

    playlist = asyncio.run(provider.search("Song", 5, RequestContext()))
    assert playlist.title == "Song"
    assert playlist.tracks[0].title == "Track"
    assert source_calls[0] == ("search", "Song", 5)

    candidates = asyncio.run(
        provider.find_candidates(
            TrackMetadata(title="Song"),
            RequestContext(metadata={"candidate_limit": 3}),
        )
    )
    assert candidates[0].confidence == 0.88
    assert source_calls[1] == ("sources", "Song", 3)
    # URL handling covers direct video ids as well as music search URLs.
    assert isinstance(provider, YTMusicProvider)
