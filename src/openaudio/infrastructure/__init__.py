"""Infrastructure adapters and process-wide helpers."""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS: dict[str, tuple[str, str]] = {
    "CookieRecord": (".http", "CookieRecord"),
    "DiskCache": (".cache", "DiskCache"),
    "HttpClient": (".http", "HttpClient"),
    "HttpClientConfig": (".http", "HttpClientConfig"),
    "MemoryCache": (".cache", "MemoryCache"),
    "TieredCache": (".cache", "TieredCache"),
    "cache_key": (".cache", "cache_key"),
    "content_digest": (".cache", "content_digest"),
    "make_cache_key": (".cache", "make_cache_key"),
    "parse_netscape_cookies": (".http", "parse_netscape_cookies"),
    "parse_retry_after": (".http", "parse_retry_after"),
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attribute = target
    value = getattr(import_module(module_name, __name__), attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
