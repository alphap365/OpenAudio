from __future__ import annotations

import asyncio
import threading
import time

import pytest

from openaudio.app.cancellation import CancellationToken
from openaudio.domain.models import PlaylistInfo, TrackMetadata
from openaudio.providers import cache as provider_cache
from openaudio.providers.base import RequestContext


def test_playlist_and_track_round_trip_through_dict_helpers():
    track = TrackMetadata(
        title="Song",
        artists=["Artist"],
        album="Album",
        duration_seconds=12.5,
        source_url="https://example.test/song",
        source_provider="spotify",
        source_id="id",
    )
    playlist = PlaylistInfo(title="List", tracks=[track], source_type="spotify")

    restored_track = provider_cache.track_from_dict(provider_cache.track_to_dict(track))
    restored_playlist = provider_cache.playlist_from_dict(
        provider_cache.playlist_to_dict(playlist)
    )

    assert restored_track == track
    assert restored_playlist.title == "List"
    assert restored_playlist.tracks == [track]


def test_provider_cache_key_includes_credential_mode_and_parts():
    anonymous = provider_cache.provider_cache_key("search", "spotify", "Song", 5)
    user = provider_cache.provider_cache_key(
        "search", "spotify", "Song", 5, ctx=RequestContext(credential_mode="user")
    )

    assert anonymous != user
    assert anonymous.startswith("search:spotify:anonymous:")
    assert user.startswith("search:spotify:user:")


def test_run_blocking_returns_value_from_worker_thread():
    assert asyncio.run(provider_cache.run_blocking(lambda value: value * 2, 21)) == 42


def test_cache_artwork_stores_content_addressed_blob_once(tmp_path):
    calls = []

    def loader(url):
        calls.append(url)
        return b"image-bytes"

    async def run():
        first = await provider_cache.cache_artwork(
            "https://example.test/cover.jpg", loader
        )
        second = await provider_cache.cache_artwork(
            "https://example.test/cover.jpg", loader
        )
        return first, second

    first, second = asyncio.run(run())

    assert first == second
    assert first is not None and first.read_bytes() == b"image-bytes"
    assert calls == ["https://example.test/cover.jpg"]
    assert asyncio.run(provider_cache.cache_artwork("", loader)) is None


def test_run_blocking_rejects_cancelled_and_timed_out_calls():
    token = CancellationToken()
    token.cancel()
    with pytest.raises(Exception, match="cancel"):
        asyncio.run(
            provider_cache.run_blocking(
                lambda: "never", ctx=RequestContext(cancellation=token)
            )
        )

    with pytest.raises(TimeoutError):
        asyncio.run(
            provider_cache.run_blocking(
                lambda: time.sleep(0.2),
                ctx=RequestContext(timeout=0.01),
            )
        )


def test_set_and_reset_provider_cache_restore_injected_cache(tmp_path):
    provided = provider_cache.create_provider_cache(tmp_path / "cache")
    previous = provider_cache.set_provider_cache(provided)
    try:
        assert provider_cache.get_provider_cache() is provided
        provided.set("k", "v")
    finally:
        provider_cache.set_provider_cache(previous)
        provider_cache.reset_provider_cache(clear=True)

    assert provider_cache.get_provider_cache() is not provided


def test_prefetch_returns_results_errors_bounds_and_cancels():
    from openaudio.download.downloader import DownloadCancelled
    from openaudio.download.prefetch import CandidatePrefetcher

    gate = threading.Event()
    calls = []

    def resolver(url):
        calls.append(url)
        gate.wait(timeout=2)
        if url.endswith("bad"):
            raise RuntimeError("boom")
        return (f"stream://{url}", {"referer": "test"})

    prefetcher = CandidatePrefetcher(resolver, max_pending=2)
    try:
        assert prefetcher.submit("https://youtube.com/watch?v=one") is True
        assert prefetcher.submit("https://youtube.com/watch?v=one") is False
        assert prefetcher.submit("https://youtube.com/watch?v=bad") is True
        assert prefetcher.submit("https://youtube.com/watch?v=three") is False
        assert prefetcher.pending_count == 2

        gate.set()
        assert prefetcher.wait("https://youtube.com/watch?v=one", timeout=2) == (
            "stream://https://youtube.com/watch?v=one",
            {"referer": "test"},
        )
        assert prefetcher.is_ready("https://youtube.com/watch?v=one")
        with pytest.raises(RuntimeError, match="boom"):
            prefetcher.wait("https://youtube.com/watch?v=bad", timeout=2)
        assert (
            prefetcher.wait("https://youtube.com/watch?v=unknown", timeout=0.01) is None
        )
        prefetcher.discard("https://youtube.com/watch?v=one")
        assert prefetcher.wait("https://youtube.com/watch?v=one", timeout=0.01) is None
        assert prefetcher.submit("https://youtube.com/watch?v=four") is True
    finally:
        prefetcher.close()

    assert prefetcher.stopped is True
    assert calls

    cancel = threading.Event()
    cancel.set()
    cancelled = CandidatePrefetcher(resolver, cancel_event=cancel)
    try:
        assert cancelled.submit("https://youtube.com/watch?v=cancel") is True
        with pytest.raises(DownloadCancelled):
            cancelled.wait("https://youtube.com/watch?v=cancel", timeout=2)
    finally:
        cancelled.close()
