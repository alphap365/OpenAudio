"""Shared provider caching and async bridge helpers.

Provider adapters use a memory LRU fronting a disk cache under the
platform cache directory. Tests and integrations can inject their own
:class:`~openaudio.infrastructure.cache.TieredCache` via
:func:`set_provider_cache`.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any, TypeVar

from openaudio.config.paths import cache_dir
from openaudio.domain.models import PlaylistInfo, TrackMetadata
from openaudio.infrastructure.cache import (
    DiskCache,
    MemoryCache,
    TieredCache,
    make_cache_key,
)
from openaudio.providers.base import RequestContext

T = TypeVar("T")

SEARCH_TTL = 300.0
DETAIL_TTL = 24 * 60 * 60.0
STREAM_URL_TTL = 30 * 60.0
ARTWORK_TTL = 7 * 24 * 60 * 60.0
LYRICS_TTL = 7 * 24 * 60 * 60.0

_cache_lock = threading.RLock()
_provider_cache: TieredCache | None = None


def create_provider_cache(root: Path | str | None = None) -> TieredCache:
    """Create a memory+disk cache rooted at *root* (or the platform cache)."""

    disk_root = Path(root).expanduser() if root is not None else cache_dir()
    return TieredCache(
        memory=MemoryCache(max_size=512),
        disk=DiskCache(root=disk_root, filename="provider-cache.sqlite3"),
    )


def get_provider_cache() -> TieredCache:
    """Return the lazily created process-wide provider cache."""

    global _provider_cache
    with _cache_lock:
        if _provider_cache is None:
            _provider_cache = create_provider_cache()
        return _provider_cache


def set_provider_cache(cache: TieredCache | None) -> TieredCache | None:
    """Replace the process-wide provider cache and return the previous one."""

    global _provider_cache
    with _cache_lock:
        previous = _provider_cache
        _provider_cache = cache
        return previous


def reset_provider_cache(*, clear: bool = True) -> None:
    """Close and discard the process-wide cache (optionally clearing it)."""

    global _provider_cache
    with _cache_lock:
        cache = _provider_cache
        _provider_cache = None
    if cache is not None:
        try:
            if clear:
                cache.clear()
        except Exception:
            pass
        try:
            cache.close()
        except Exception:
            pass


def playlist_to_dict(playlist: PlaylistInfo) -> dict[str, Any]:
    return asdict(playlist)


def playlist_from_dict(data: Mapping[str, Any]) -> PlaylistInfo:
    raw = dict(data)
    tracks = [
        TrackMetadata(**item) if isinstance(item, Mapping) else item
        for item in (raw.pop("tracks", None) or [])
    ]
    return PlaylistInfo(tracks=tracks, **raw)


def track_to_dict(track: TrackMetadata) -> dict[str, Any]:
    return asdict(track)


def track_from_dict(data: Mapping[str, Any]) -> TrackMetadata:
    return TrackMetadata(**dict(data))


async def run_blocking(
    func: Callable[..., T],
    *args: Any,
    ctx: RequestContext | None = None,
    **kwargs: Any,
) -> T:
    """Run a blocking provider call in a worker thread with cancellation."""

    if ctx is not None and ctx.cancellation is not None:
        ctx.cancellation.raise_if_cancelled()
    coro = asyncio.to_thread(func, *args, **kwargs)
    if ctx is not None and ctx.timeout is not None:
        try:
            result = await asyncio.wait_for(coro, timeout=ctx.timeout)
        except asyncio.TimeoutError as exc:
            raise TimeoutError(f"Blocking call timed out after {ctx.timeout}s") from exc
    else:
        result = await coro
    if ctx is not None and ctx.cancellation is not None:
        ctx.cancellation.raise_if_cancelled()
    return result


def provider_cache_key(
    namespace: str,
    provider: str,
    *parts: Any,
    ctx: RequestContext | None = None,
) -> str:
    credential_mode = ctx.credential_mode if ctx is not None else "anonymous"
    return make_cache_key(namespace, provider, credential_mode, *parts)


async def cached_provider_value(
    key: str,
    loader: Callable[[], Any | Awaitable[Any]],
    *,
    ttl: float,
) -> Any:
    """Read/write a serializable value through the provider tiered cache."""

    cache = get_provider_cache()
    return await cache.get_or_create(key, loader, ttl=ttl)


async def cache_artwork(
    url: str,
    loader: Callable[[str], Any | Awaitable[Any]],
    *,
    ctx: RequestContext | None = None,
) -> Path | None:
    """Fetch, content-address, and cache artwork bytes for *url*.

    ``loader`` receives the URL and returns raw image bytes (sync or async).
    Returns the cached blob path, or ``None`` when no bytes were produced.
    """

    if not url:
        return None
    cache = get_provider_cache()
    key = provider_cache_key("artwork", "artwork", url, ctx=ctx)

    def lookup() -> bytes | None:
        digest = cache.get(key)
        if not isinstance(digest, str) or not digest:
            return None
        return cache.read_blob(digest)

    existing = lookup()
    if existing is not None:
        return cache.blob_path(str(cache.get(key)))

    if ctx is not None and ctx.cancellation is not None:
        ctx.cancellation.raise_if_cancelled()
    raw: Any = loader(url)
    if asyncio.iscoroutine(raw):
        raw = await raw
    data = bytes(raw) if raw is not None else b""
    if not data:
        return None
    digest = cache.store_blob(data)
    cache.set(key, digest, ttl=ARTWORK_TTL)
    return cache.blob_path(digest)


def store_artwork(data: bytes) -> Path:
    """Store content-addressed artwork bytes and return the blob path."""

    return get_provider_cache().store_artwork(data)


def read_artwork(digest: str) -> bytes | None:
    return get_provider_cache().read_blob(digest)


__all__ = [
    "ARTWORK_TTL",
    "DETAIL_TTL",
    "LYRICS_TTL",
    "SEARCH_TTL",
    "STREAM_URL_TTL",
    "cache_artwork",
    "cached_provider_value",
    "create_provider_cache",
    "get_provider_cache",
    "playlist_from_dict",
    "playlist_to_dict",
    "provider_cache_key",
    "read_artwork",
    "reset_provider_cache",
    "run_blocking",
    "set_provider_cache",
    "store_artwork",
    "track_from_dict",
    "track_to_dict",
]
