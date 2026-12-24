"""Async HTTP client layer with pooling, retries, host limits, and cookies."""

from __future__ import annotations

import asyncio
import copy
import email.utils
import random
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import timezone
from pathlib import Path
from typing import Any

import httpx

IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
RETRYABLE_STATUS_CODES = frozenset({408, 425, 429, 500, 502, 503, 504})


def _default_user_agent() -> str:
    try:
        from openaudio import __version__
    except Exception:  # pragma: no cover - import cycle safety
        return "OpenAudio"
    return f"OpenAudio/{__version__}"


DEFAULT_USER_AGENT = _default_user_agent()
DEFAULT_TIMEOUT = 15.0
DEFAULT_MAX_CONNECTIONS = 20
DEFAULT_MAX_KEEPALIVE_CONNECTIONS = 10
DEFAULT_KEEPALIVE_EXPIRY = 30.0
DEFAULT_MAX_CONCURRENCY_PER_HOST = 4
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BACKOFF = 0.25
DEFAULT_RETRY_MAX_BACKOFF = 5.0
DEFAULT_RETRY_JITTER = 0.25


@dataclass(frozen=True, slots=True)
class CookieRecord:
    """A cookie parsed from a Netscape ``cookies.txt`` line."""

    domain: str
    path: str
    name: str
    value: str
    secure: bool = False
    expires: float | None = None
    http_only: bool = False


@dataclass(frozen=True, slots=True)
class HttpClientConfig:
    """Validated transport settings for :class:`HttpClient`."""

    base_url: str = ""
    timeout: float = DEFAULT_TIMEOUT
    connect_timeout: float | None = None
    max_connections: int = DEFAULT_MAX_CONNECTIONS
    max_keepalive_connections: int = DEFAULT_MAX_KEEPALIVE_CONNECTIONS
    keepalive_expiry: float = DEFAULT_KEEPALIVE_EXPIRY
    max_concurrency_per_host: int = DEFAULT_MAX_CONCURRENCY_PER_HOST
    max_retries: int = DEFAULT_MAX_RETRIES
    retry_backoff: float = DEFAULT_RETRY_BACKOFF
    retry_max_backoff: float = DEFAULT_RETRY_MAX_BACKOFF
    retry_jitter: float = DEFAULT_RETRY_JITTER
    user_agent: str = DEFAULT_USER_AGENT
    follow_redirects: bool = True
    http2: bool = False

    def __post_init__(self) -> None:
        if self.timeout <= 0:
            raise ValueError("timeout must be positive")
        if self.connect_timeout is not None and self.connect_timeout <= 0:
            raise ValueError("connect_timeout must be positive")
        if self.max_connections < 1:
            raise ValueError("max_connections must be at least 1")
        if self.max_keepalive_connections < 0:
            raise ValueError("max_keepalive_connections cannot be negative")
        if self.keepalive_expiry < 0:
            raise ValueError("keepalive_expiry cannot be negative")
        if self.max_concurrency_per_host < 1:
            raise ValueError("max_concurrency_per_host must be at least 1")
        if self.max_retries < 0:
            raise ValueError("max_retries cannot be negative")
        if self.retry_backoff < 0:
            raise ValueError("retry_backoff cannot be negative")
        if self.retry_max_backoff < 0:
            raise ValueError("retry_max_backoff cannot be negative")
        if not 0 <= self.retry_jitter <= 1:
            raise ValueError("retry_jitter must be between 0 and 1")
        if not self.user_agent.strip():
            raise ValueError("user_agent cannot be empty")


def parse_retry_after(
    value: str | None, *, now: float | None = None
) -> float | None:
    """Parse a ``Retry-After`` header as delta seconds or HTTP date."""

    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        parsed = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError, OverflowError):
        return None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    current = time.time() if now is None else now
    return max(0.0, parsed.timestamp() - current)


def parse_netscape_cookies(
    text: str, *, now: float | None = None
) -> tuple[CookieRecord, ...]:
    """Parse Netscape ``cookies.txt`` content, skipping comments and expired rows."""

    current = time.time() if now is None else now
    records: list[CookieRecord] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        http_only = False
        if line.startswith("#HttpOnly_"):
            http_only = True
            line = line[len("#HttpOnly_") :]
        elif line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) < 7:
            continue
        domain, _flag, path, secure, expires_text, name = fields[:6]
        value = "\t".join(fields[6:])
        if not name:
            continue
        expires: float | None = None
        try:
            expires_value = float(expires_text)
        except ValueError:
            expires_value = 0.0
        if expires_value > 0:
            if expires_value <= current:
                continue
            expires = expires_value
        records.append(
            CookieRecord(
                domain=domain,
                path=path or "/",
                name=name,
                value=value,
                secure=secure.upper() == "TRUE",
                expires=expires,
                http_only=http_only,
            )
        )
    return tuple(records)


def _copy_cookies(cookies: httpx.Cookies) -> httpx.Cookies:
    copied = httpx.Cookies()
    for cookie in cookies.jar:
        copied.jar.set_cookie(copy.copy(cookie))
    return copied


class HttpClient:
    """Async HTTP client with retries, per-host limits, and cookie support.

    Requests are retried only for idempotent methods by default. Pass an
    explicit ``retries=`` value to retry a non-idempotent request that carries
    an idempotency key. Responses are returned without raising for HTTP status
    codes; convenience ``get_json``/``get_text`` methods raise on errors.
    """

    def __init__(
        self,
        config: HttpClientConfig | None = None,
        *,
        base_url: str = "",
        timeout: float = DEFAULT_TIMEOUT,
        connect_timeout: float | None = None,
        max_connections: int = DEFAULT_MAX_CONNECTIONS,
        max_keepalive_connections: int = DEFAULT_MAX_KEEPALIVE_CONNECTIONS,
        keepalive_expiry: float = DEFAULT_KEEPALIVE_EXPIRY,
        max_concurrency_per_host: int = DEFAULT_MAX_CONCURRENCY_PER_HOST,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_backoff: float = DEFAULT_RETRY_BACKOFF,
        retry_max_backoff: float = DEFAULT_RETRY_MAX_BACKOFF,
        retry_jitter: float = DEFAULT_RETRY_JITTER,
        user_agent: str = DEFAULT_USER_AGENT,
        follow_redirects: bool = True,
        http2: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
        client: httpx.AsyncClient | None = None,
        headers: Mapping[str, str] | None = None,
        cookies: Mapping[str, str] | httpx.Cookies | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
        random_source: Callable[[], float] | None = None,
    ) -> None:
        if config is None:
            config = HttpClientConfig(
                base_url=base_url,
                timeout=timeout,
                connect_timeout=connect_timeout,
                max_connections=max_connections,
                max_keepalive_connections=max_keepalive_connections,
                keepalive_expiry=keepalive_expiry,
                max_concurrency_per_host=max_concurrency_per_host,
                max_retries=max_retries,
                retry_backoff=retry_backoff,
                retry_max_backoff=retry_max_backoff,
                retry_jitter=retry_jitter,
                user_agent=user_agent,
                follow_redirects=follow_redirects,
                http2=http2,
            )
        self.config = config
        self._sleep = sleep if sleep is not None else asyncio.sleep
        self._random = (
            random_source if random_source is not None else random.random
        )
        self._host_semaphores: dict[str, asyncio.Semaphore] = {}
        self._closed = False

        if client is not None:
            self._client = client
            self._owns_client = False
        else:
            merged_headers = {
                "user-agent": config.user_agent,
                "accept": "*/*",
            }
            if headers:
                merged_headers.update(headers)
            cookie_jar: httpx.Cookies | None
            if isinstance(cookies, httpx.Cookies):
                cookie_jar = _copy_cookies(cookies)
            else:
                cookie_jar = httpx.Cookies(
                    dict(cookies) if cookies is not None else None
                )
            effective_connect = (
                config.connect_timeout
                if config.connect_timeout is not None
                else config.timeout
            )
            self._client = httpx.AsyncClient(
                base_url=config.base_url,
                timeout=httpx.Timeout(
                    config.timeout, connect=effective_connect
                ),
                limits=httpx.Limits(
                    max_connections=config.max_connections,
                    max_keepalive_connections=config.max_keepalive_connections,
                    keepalive_expiry=config.keepalive_expiry,
                ),
                headers=merged_headers,
                cookies=cookie_jar,
                follow_redirects=config.follow_redirects,
                transport=transport,
                http2=config.http2,
            )
            self._owns_client = True

    @property
    def client(self) -> httpx.AsyncClient:
        return self._client

    @property
    def cookies(self) -> httpx.Cookies:
        return self._client.cookies

    @property
    def closed(self) -> bool:
        return self._closed or self._client.is_closed

    def _host_semaphore(self, url: str) -> asyncio.Semaphore:
        parsed = httpx.URL(url)
        if not parsed.host and self._client.base_url:
            parsed = self._client.base_url.join(url)
        host = parsed.host or ""
        semaphore = self._host_semaphores.get(host)
        if semaphore is None:
            semaphore = asyncio.Semaphore(self.config.max_concurrency_per_host)
            self._host_semaphores[host] = semaphore
        return semaphore

    def _retry_delay(
        self, retry_number: int, retry_after: float | None = None
    ) -> float:
        if retry_after is not None:
            return max(0.0, retry_after)
        base = min(
            self.config.retry_max_backoff,
            self.config.retry_backoff * (2 ** max(0, retry_number - 1)),
        )
        if self.config.retry_jitter and base > 0:
            spread = self.config.retry_jitter
            base *= 1.0 + spread * (2.0 * self._random() - 1.0)
        return max(0.0, min(self.config.retry_max_backoff, base))

    async def _wait_before_retry(
        self,
        retry_number: int,
        retry_after: float | None,
        token: Any,
    ) -> None:
        delay = self._retry_delay(retry_number, retry_after)
        if token is None:
            if delay > 0:
                await self._sleep(delay)
            return
        token.raise_if_cancelled()
        remaining = delay
        while remaining > 0:
            token.raise_if_cancelled()
            step = min(0.05, remaining)
            await self._sleep(step)
            remaining -= step
        token.raise_if_cancelled()

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: Any = None,
        content: Any = None,
        data: Any = None,
        files: Any = None,
        json: Any = None,
        headers: Any = None,
        cookies: Any = None,
        auth: Any = None,
        follow_redirects: bool | None = None,
        timeout: Any = None,
        extensions: Any = None,
        retries: int | None = None,
        idempotent: bool | None = None,
        token: Any = None,
        **kwargs: Any,
    ) -> httpx.Response:
        if self._closed or self._client.is_closed:
            raise RuntimeError("HttpClient is closed")
        verb = method.upper()
        max_retries = self.config.max_retries if retries is None else retries
        if max_retries < 0:
            raise ValueError("retries cannot be negative")
        if idempotent is None:
            idempotent = verb in IDEMPOTENT_METHODS
        retry_allowed = bool(idempotent) or retries is not None

        send_kwargs: dict[str, Any] = {
            "params": params,
            "content": content,
            "data": data,
            "files": files,
            "json": json,
            "headers": headers,
            "cookies": cookies,
            "auth": auth,
            "follow_redirects": follow_redirects,
            "timeout": timeout,
            "extensions": extensions,
        }
        send_kwargs.update(kwargs)
        send_kwargs = {
            key: value
            for key, value in send_kwargs.items()
            if value is not None
        }
        semaphore = self._host_semaphore(url)
        attempt = 0
        while True:
            if token is not None:
                token.raise_if_cancelled()
            try:
                async with semaphore:
                    response = await self._client.request(
                        verb, url, **send_kwargs
                    )
            except httpx.TransportError:
                if not retry_allowed or attempt >= max_retries:
                    raise
                attempt += 1
                await self._wait_before_retry(attempt, None, token)
                continue

            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and retry_allowed
                and attempt < max_retries
            ):
                retry_after = parse_retry_after(
                    response.headers.get("retry-after")
                )
                await response.aclose()
                attempt += 1
                await self._wait_before_retry(attempt, retry_after, token)
                continue
            return response

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", url, **kwargs)

    async def head(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("HEAD", url, **kwargs)

    async def options(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("OPTIONS", url, **kwargs)

    async def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("POST", url, **kwargs)

    async def put(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("PUT", url, **kwargs)

    async def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("PATCH", url, **kwargs)

    async def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("DELETE", url, **kwargs)

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        response = await self.get(url, **kwargs)
        response.raise_for_status()
        return response.json()

    async def get_text(self, url: str, **kwargs: Any) -> str:
        response = await self.get(url, **kwargs)
        response.raise_for_status()
        return response.text

    async def get_bytes(self, url: str, **kwargs: Any) -> bytes:
        response = await self.get(url, **kwargs)
        response.raise_for_status()
        return response.content

    def set_cookie(
        self, name: str, value: str, *, domain: str = "", path: str = "/"
    ) -> None:
        self._client.cookies.set(name, value, domain=domain, path=path)

    def set_cookies(
        self, cookies: Mapping[str, str] | httpx.Cookies
    ) -> None:
        if isinstance(cookies, httpx.Cookies):
            for cookie in cookies.jar:
                self._client.cookies.jar.set_cookie(copy.copy(cookie))
            return
        for name, value in cookies.items():
            self._client.cookies.set(name, str(value))

    def clear_cookies(self) -> None:
        self._client.cookies.clear()

    def load_cookie_file(self, path: Path | str) -> int:
        """Load a Netscape ``cookies.txt`` file into the client cookie jar."""

        target = Path(path).expanduser()
        records = parse_netscape_cookies(
            target.read_text(encoding="utf-8")
        )
        for record in records:
            self._client.cookies.set(
                record.name,
                record.value,
                domain=record.domain,
                path=record.path,
            )
        return len(records)

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._host_semaphores.clear()
        if self._owns_client:
            await self._client.aclose()

    close = aclose

    async def __aenter__(self) -> HttpClient:
        if self._closed or self._client.is_closed:
            raise RuntimeError("HttpClient is closed")
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()


__all__ = [
    "CookieRecord",
    "DEFAULT_USER_AGENT",
    "HttpClient",
    "HttpClientConfig",
    "IDEMPOTENT_METHODS",
    "RETRYABLE_STATUS_CODES",
    "parse_netscape_cookies",
    "parse_retry_after",
]
