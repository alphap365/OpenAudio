"""In-memory and on-disk caches with TTLs, artwork blobs, and single-flight."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import inspect
import json
import os
import sqlite3
import tempfile
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from pathlib import Path
from threading import RLock
from typing import Any

from openaudio.config.paths import cache_dir

_MISSING = object()


class _UnsetTtl:
    __slots__ = ()


_UNSET_TTL = _UnsetTtl()


def make_cache_key(
    namespace: str,
    provider: str,
    credential_mode: str = "anonymous",
    *parts: Any,
) -> str:
    """Build a cache key namespaced by provider and credential mode."""

    payload = json.dumps(
        {
            "namespace": namespace,
            "provider": provider,
            "credential_mode": credential_mode,
            "parts": parts,
        },
        sort_keys=True,
        ensure_ascii=False,
        default=str,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    safe_namespace = namespace.replace(":", "_")
    safe_provider = provider.replace(":", "_")
    safe_mode = credential_mode.replace(":", "_")
    return f"{safe_namespace}:{safe_provider}:{safe_mode}:{digest}"


cache_key = make_cache_key


def content_digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class MemoryCache:
    """Small thread-safe LRU cache with optional per-entry TTL."""

    def __init__(
        self,
        max_size: int = 256,
        *,
        default_ttl: float | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_size < 1:
            raise ValueError("max_size must be at least 1")
        self.max_size = max_size
        self.default_ttl = default_ttl
        self._clock = clock
        self._items: OrderedDict[str, tuple[Any, float | None]] = OrderedDict()
        self._lock = RLock()

    def _is_expired(self, expires_at: float | None) -> bool:
        return expires_at is not None and expires_at <= self._clock()

    def _prune_expired(self) -> None:
        expired = [
            key
            for key, (_value, expires_at) in self._items.items()
            if self._is_expired(expires_at)
        ]
        for key in expired:
            self._items.pop(key, None)

    def lookup(self, key: str) -> tuple[bool, Any]:
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return False, None
            value, expires_at = item
            if self._is_expired(expires_at):
                self._items.pop(key, None)
                return False, None
            self._items.move_to_end(key)
            return True, value

    def get(self, key: str, default: Any = None) -> Any:
        found, value = self.lookup(key)
        return value if found else default

    def set(
        self,
        key: str,
        value: Any,
        ttl: float | None | _UnsetTtl = _UNSET_TTL,
    ) -> None:
        effective_ttl = (
            self.default_ttl if isinstance(ttl, _UnsetTtl) else ttl
        )
        expires_at = (
            None
            if effective_ttl is None
            else self._clock() + max(0.0, float(effective_ttl))
        )
        with self._lock:
            self._prune_expired()
            self._items[key] = (value, expires_at)
            self._items.move_to_end(key)
            while len(self._items) > self.max_size:
                self._items.popitem(last=False)

    def delete(self, key: str) -> bool:
        with self._lock:
            return self._items.pop(key, _MISSING) is not _MISSING

    def invalidate(self, prefix: str) -> int:
        with self._lock:
            keys = [key for key in self._items if key.startswith(prefix)]
            for key in keys:
                self._items.pop(key, None)
            return len(keys)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def keys(self) -> tuple[str, ...]:
        with self._lock:
            self._prune_expired()
            return tuple(self._items)

    def __len__(self) -> int:
        with self._lock:
            self._prune_expired()
            return len(self._items)

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        found, _value = self.lookup(key)
        return found


class DiskCache:
    """SQLite-backed JSON cache with TTLs and content-addressed artwork blobs."""

    def __init__(
        self,
        root: Path | str | None = None,
        *,
        filename: str = "cache.sqlite3",
        default_ttl: float | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.root = (
            Path(root).expanduser() if root is not None else cache_dir()
        )
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / filename
        self.default_ttl = default_ttl
        self._clock = clock
        self._lock = RLock()
        self._connection: sqlite3.Connection | None = sqlite3.connect(
            str(self.db_path), check_same_thread=False, timeout=10.0
        )
        with self._lock:
            connection = self._require_connection()
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS cache_entries (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_cache_expires "
                "ON cache_entries(expires_at)"
            )
            connection.commit()

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("DiskCache is closed")
        return self._connection

    def lookup(self, key: str) -> tuple[bool, Any]:
        with self._lock:
            connection = self._require_connection()
            row = connection.execute(
                "SELECT value, expires_at FROM cache_entries WHERE key = ?",
                (key,),
            ).fetchone()
            if row is None:
                return False, None
            value_text, expires_at = row
            if expires_at is not None and expires_at <= self._clock():
                connection.execute(
                    "DELETE FROM cache_entries WHERE key = ?", (key,)
                )
                connection.commit()
                return False, None
            try:
                value = json.loads(value_text)
            except (TypeError, ValueError):
                connection.execute(
                    "DELETE FROM cache_entries WHERE key = ?", (key,)
                )
                connection.commit()
                return False, None
            return True, value

    def get(self, key: str, default: Any = None) -> Any:
        found, value = self.lookup(key)
        return value if found else default

    def set(
        self,
        key: str,
        value: Any,
        ttl: float | None | _UnsetTtl = _UNSET_TTL,
    ) -> None:
        serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        effective_ttl = (
            self.default_ttl if isinstance(ttl, _UnsetTtl) else ttl
        )
        created_at = self._clock()
        expires_at = (
            None
            if effective_ttl is None
            else created_at + max(0.0, float(effective_ttl))
        )
        with self._lock:
            connection = self._require_connection()
            connection.execute(
                """
                INSERT INTO cache_entries(key, value, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (key, serialized, created_at, expires_at),
            )
            connection.commit()

    def delete(self, key: str) -> bool:
        with self._lock:
            connection = self._require_connection()
            cursor = connection.execute(
                "DELETE FROM cache_entries WHERE key = ?", (key,)
            )
            connection.commit()
            return cursor.rowcount > 0

    def invalidate(self, prefix: str) -> int:
        escaped = (
            prefix.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        with self._lock:
            connection = self._require_connection()
            cursor = connection.execute(
                "DELETE FROM cache_entries WHERE key LIKE ? ESCAPE '\\'",
                (f"{escaped}%",),
            )
            connection.commit()
            return int(cursor.rowcount)

    def cleanup_expired(self) -> int:
        with self._lock:
            connection = self._require_connection()
            cursor = connection.execute(
                "DELETE FROM cache_entries WHERE expires_at IS NOT NULL "
                "AND expires_at <= ?",
                (self._clock(),),
            )
            connection.commit()
            return int(cursor.rowcount)

    def clear(self) -> None:
        with self._lock:
            connection = self._require_connection()
            connection.execute("DELETE FROM cache_entries")
            connection.commit()

    def __len__(self) -> int:
        self.cleanup_expired()
        with self._lock:
            connection = self._require_connection()
            row = connection.execute("SELECT COUNT(*) FROM cache_entries").fetchone()
            return int(row[0]) if row else 0

    # Content-addressed artwork blobs live under ``<root>/artwork``.
    @property
    def artwork_dir(self) -> Path:
        return self.root / "artwork"

    def blob_path(self, digest: str) -> Path:
        return self.artwork_dir / str(digest)

    def store_blob(self, data: bytes | bytearray | memoryview) -> str:
        raw = bytes(data)
        digest = content_digest(raw)
        target = self.blob_path(digest)
        if target.is_file():
            return digest
        self.artwork_dir.mkdir(parents=True, exist_ok=True)
        handle, temp_name = tempfile.mkstemp(
            prefix=f"{digest}.", suffix=".tmp", dir=str(self.artwork_dir)
        )
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(raw)
            os.replace(temp_name, target)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(temp_name)
            raise
        return digest

    def store_artwork(self, data: bytes | bytearray | memoryview) -> Path:
        return self.blob_path(self.store_blob(data))

    def read_blob(self, digest: str) -> bytes | None:
        target = self.blob_path(digest)
        try:
            return target.read_bytes()
        except OSError:
            return None

    def delete_blob(self, digest: str) -> bool:
        target = self.blob_path(digest)
        try:
            target.unlink()
            return True
        except FileNotFoundError:
            return False

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                try:
                    self._connection.close()
                finally:
                    self._connection = None

    def __enter__(self) -> DiskCache:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


class TieredCache:
    """Memory LRU in front of a disk cache, with async request coalescing."""

    def __init__(
        self,
        memory: MemoryCache | None = None,
        disk: DiskCache | None = None,
        *,
        default_ttl: float | None = None,
    ) -> None:
        self.default_ttl = default_ttl
        self.memory = (
            memory
            if memory is not None
            else MemoryCache(default_ttl=default_ttl)
        )
        self.disk = (
            disk if disk is not None else DiskCache(default_ttl=default_ttl)
        )
        self._inflight: dict[tuple[int, str], asyncio.Future[Any]] = {}

    def lookup(self, key: str) -> tuple[bool, Any]:
        found, value = self.memory.lookup(key)
        if found:
            return True, value
        found, value = self.disk.lookup(key)
        if found:
            self.memory.set(key, value, ttl=self.default_ttl)
            return True, value
        return False, None

    def get(self, key: str, default: Any = None) -> Any:
        found, value = self.lookup(key)
        return value if found else default

    def set(
        self,
        key: str,
        value: Any,
        ttl: float | None | _UnsetTtl = _UNSET_TTL,
    ) -> None:
        self.memory.set(key, value, ttl=ttl)
        self.disk.set(key, value, ttl=ttl)

    def delete(self, key: str) -> bool:
        memory_deleted = self.memory.delete(key)
        disk_deleted = self.disk.delete(key)
        return memory_deleted or disk_deleted

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        found, _value = self.lookup(key)
        return found

    def invalidate(self, prefix: str) -> int:
        return max(self.memory.invalidate(prefix), self.disk.invalidate(prefix))

    def clear(self) -> None:
        self.memory.clear()
        self.disk.clear()

    def cleanup_expired(self) -> int:
        return self.disk.cleanup_expired()

    def store_blob(self, data: bytes | bytearray | memoryview) -> str:
        return self.disk.store_blob(data)

    def store_artwork(self, data: bytes | bytearray | memoryview) -> Path:
        return self.disk.store_artwork(data)

    def blob_path(self, digest: str) -> Path:
        return self.disk.blob_path(digest)

    def read_blob(self, digest: str) -> bytes | None:
        return self.disk.read_blob(digest)

    def delete_blob(self, digest: str) -> bool:
        return self.disk.delete_blob(digest)

    async def get_or_create(
        self,
        key: str,
        loader: Callable[[], Any | Awaitable[Any]],
        *,
        ttl: float | None | _UnsetTtl = _UNSET_TTL,
    ) -> Any:
        """Return cached value or coalesce concurrent calls to *loader*."""

        found, value = self.lookup(key)
        if found:
            return value
        loop = asyncio.get_running_loop()
        inflight_key = (id(loop), key)
        existing = self._inflight.get(inflight_key)
        if existing is not None and existing.get_loop() is loop:
            return await asyncio.shield(existing)
        future: asyncio.Future[Any] = loop.create_future()
        future.add_done_callback(
            lambda done: None
            if done.cancelled()
            else done.exception()
        )
        self._inflight[inflight_key] = future
        try:
            result = loader()
            if inspect.isawaitable(result):
                result = await result
            self.set(key, result, ttl=ttl)
            if not future.done():
                future.set_result(result)
            return result
        except BaseException as exc:
            if not future.done():
                future.set_exception(exc)
            raise
        finally:
            if self._inflight.get(inflight_key) is future:
                del self._inflight[inflight_key]

    @property
    def inflight_count(self) -> int:
        return len(self._inflight)

    def close(self) -> None:
        self.disk.close()

    def __enter__(self) -> TieredCache:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


__all__ = [
    "DiskCache",
    "MemoryCache",
    "TieredCache",
    "cache_key",
    "content_digest",
    "make_cache_key",
]
