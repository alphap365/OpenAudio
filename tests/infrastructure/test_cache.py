from __future__ import annotations

import asyncio

import pytest

from openaudio.infrastructure import (
    DiskCache,
    MemoryCache,
    TieredCache,
    cache_key,
    make_cache_key,
)
from openaudio.infrastructure.cache import content_digest


def test_memory_cache_is_lru_with_ttl_and_prefix_invalidation():
    now = [100.0]
    cache = MemoryCache(max_size=2, clock=lambda: now[0])
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.get("a") == 1
    cache.set("c", 3)
    assert cache.lookup("b") == (False, None)
    assert cache.keys() == ("a", "c")
    assert "a" in cache
    assert 1 not in cache  # type: ignore[operator]

    cache.set("ttl", "value", ttl=5)
    assert cache.get("ttl") == "value"
    now[0] += 5
    assert cache.lookup("ttl") == (False, None)
    assert len(cache) == 1

    cache.set("prefix:one", 1)
    cache.set("prefix:two", 2, ttl=None)
    assert cache.invalidate("prefix:") == 2
    cache.set("single", 1)
    assert cache.delete("single") is True
    assert cache.delete("single") is False
    cache.clear()
    assert len(cache) == 0


def test_cache_keys_include_provider_credential_mode_and_parts():
    first = make_cache_key("search", "spotify", "anonymous", "query", 10)
    same = cache_key("search", "spotify", "anonymous", "query", 10)
    different_provider = make_cache_key(
        "search", "ytmusic", "anonymous", "query", 10
    )
    different_mode = make_cache_key(
        "search", "spotify", "authenticated", "query", 10
    )
    different_parts = make_cache_key(
        "search", "spotify", "anonymous", "query", 20
    )

    assert first == same
    assert first.startswith("search:spotify:anonymous:")
    assert len({first, different_provider, different_mode, different_parts}) == 4


def test_disk_cache_persists_ttl_entries_and_invalidates_prefixes(tmp_path):
    now = [1_000.0]
    cache = DiskCache(tmp_path, clock=lambda: now[0])
    cache.set("keep:1", {"value": 1})
    cache.set("keep:2", [1, 2, 3], ttl=10)
    cache.set("other", "x", ttl=None)
    assert cache.get("missing") is None
    assert cache.invalidate("keep:") == 2
    assert cache.delete("other") is True
    assert cache.delete("other") is False
    cache.close()

    reopened = DiskCache(tmp_path, clock=lambda: now[0])
    reopened.set("expires", "soon", ttl=2)
    assert reopened.get("expires") == "soon"
    now[0] += 2
    assert reopened.lookup("expires") == (False, None)
    reopened.set("alive", "yes")
    assert len(reopened) == 1
    reopened.close()
    with pytest.raises(RuntimeError, match="closed"):
        reopened.get("alive")

    with DiskCache(tmp_path, clock=lambda: now[0]) as final:
        assert final.get("alive") == "yes"
        assert final.get("alive") == "yes"
        assert final.cleanup_expired() == 0


def test_disk_cache_invalidation_escapes_like_wildcards(tmp_path):
    cache = DiskCache(tmp_path)
    cache.set("a_b:one", 1)
    cache.set("aXb:two", 2)
    cache.set("a%b:three", 3)
    cache.set("aZZb:four", 4)

    assert cache.invalidate("a_b:") == 1
    assert cache.invalidate("a%b:") == 1
    assert cache.get("aXb:two") == 2
    assert cache.get("aZZb:four") == 4
    cache.close()


def test_disk_cache_blobs_are_content_addressed_and_deduplicated(tmp_path):
    with DiskCache(tmp_path) as cache:
        data = b"artwork-bytes"
        digest = content_digest(data)
        assert cache.store_blob(data) == digest
        assert cache.store_blob(bytearray(data)) == digest
        blob = cache.store_artwork(memoryview(data))
        assert blob == tmp_path / "artwork" / digest
        assert blob.read_bytes() == data
        assert cache.read_blob(digest) == data
        assert cache.delete_blob(digest) is True
        assert cache.delete_blob(digest) is False
        assert cache.read_blob(digest) is None


def test_tiered_cache_reads_through_and_coalesces_single_flight(tmp_path):
    async def scenario():
        disk = DiskCache(tmp_path)
        cache = TieredCache(memory=MemoryCache(max_size=4), disk=disk)
        calls = 0
        gate = asyncio.Event()

        async def loader() -> dict[str, int]:
            nonlocal calls
            calls += 1
            await gate.wait()
            return {"value": 42}

        tasks = [
            asyncio.create_task(cache.get_or_create("shared", loader))
            for _ in range(5)
        ]
        await asyncio.sleep(0.02)
        assert calls == 1
        assert cache.inflight_count == 1
        gate.set()
        results = await asyncio.gather(*tasks)

        assert results == [{"value": 42}] * 5
        assert calls == 1
        assert cache.get("shared") == {"value": 42}
        assert await cache.get_or_create("shared", loader) == {"value": 42}
        assert calls == 1
        assert cache.inflight_count == 0

        assert await cache.get_or_create("sync", lambda: "sync-value") == "sync-value"
        assert cache.get("sync") == "sync-value"

        async def failing_loader() -> None:
            raise RuntimeError("loader failed")

        with pytest.raises(RuntimeError, match="loader failed"):
            await cache.get_or_create("failure", failing_loader)
        assert cache.get("failure") is None
        assert cache.inflight_count == 0

        cache.set("prefixed:one", 1)
        cache.set("prefixed:two", 2)
        assert cache.invalidate("prefixed:") == 2
        assert cache.delete("shared") is True
        assert cache.delete("shared") is False

        digest = cache.store_blob(b"cover")
        assert cache.read_blob(digest) == b"cover"
        assert cache.blob_path(digest).read_bytes() == b"cover"
        assert cache.delete_blob(digest) is True
        cache.clear()
        assert cache.cleanup_expired() == 0
        cache.close()

    asyncio.run(scenario())


def test_tiered_cache_defaults_to_disk_backed_memory_front(tmp_path):
    cache = TieredCache(disk=DiskCache(tmp_path), default_ttl=30)
    cache.set("key", {"ok": True})
    assert cache.memory.get("key") == {"ok": True}
    cache.memory.clear()
    assert cache.get("key") == {"ok": True}
    assert cache.memory.get("key") == {"ok": True}
    assert "key" in cache
    cache.close()
    cache.memory.clear()
    with pytest.raises(RuntimeError, match="closed"):
        cache.get("key")
