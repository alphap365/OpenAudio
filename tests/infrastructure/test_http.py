from __future__ import annotations

import asyncio
from collections import Counter

import httpx
import pytest

from openaudio.app import CancellationToken
from openaudio.domain.errors import OperationCancelled
from openaudio.infrastructure import (
    HttpClient,
    HttpClientConfig,
    parse_netscape_cookies,
    parse_retry_after,
)


def test_parse_retry_after_accepts_seconds_and_http_dates():
    assert parse_retry_after(None) is None
    assert parse_retry_after("  ") is None
    assert parse_retry_after("-5") == 0.0
    assert parse_retry_after("1.5") == 1.5
    assert parse_retry_after("not-a-date") is None
    assert parse_retry_after(
        "Wed, 21 Oct 2015 07:28:00 GMT",
        now=1445412470.0,
    ) == 10.0


def test_parse_netscape_cookies_skips_comments_expired_and_invalid_rows():
    text = "\n".join(
        [
            "# Netscape HTTP Cookie File",
            "",
            ".example.com\tTRUE\t/\tTRUE\t0\tsession\tabc",
            "#HttpOnly_.example.com\tTRUE\t/\tFALSE\t200\thttp\tonly",
            ".example.com\tTRUE\t/\tFALSE\t100\texpired\told",
            "malformed\trow",
            ".example.com\tTRUE\t/\tFALSE\t300\t\tnoname",
        ]
    )

    records = parse_netscape_cookies(text, now=150)
    assert [record.name for record in records] == ["session", "http"]
    assert records[0].domain == ".example.com"
    assert records[0].path == "/"
    assert records[0].secure is True
    assert records[0].expires is None
    assert records[0].http_only is False
    assert records[1].value == "only"
    assert records[1].expires == 200.0
    assert records[1].http_only is True


def test_http_client_retries_idempotent_requests_with_backoff_and_retry_after():
    async def scenario():
        calls: list[httpx.Request] = []
        delays: list[float] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            if len(calls) == 1:
                return httpx.Response(503, request=request)
            if len(calls) == 2:
                return httpx.Response(
                    429,
                    headers={"Retry-After": "2.5"},
                    request=request,
                )
            return httpx.Response(200, json={"ok": True}, request=request)

        async def fake_sleep(delay: float) -> None:
            delays.append(delay)

        async with HttpClient(
            transport=httpx.MockTransport(handler),
            max_retries=2,
            retry_backoff=0.5,
            retry_max_backoff=4.0,
            retry_jitter=0,
            sleep=fake_sleep,
        ) as client:
            response = await client.get("https://api.example.com/data")

        assert response.status_code == 200
        assert response.json() == {"ok": True}
        assert len(calls) == 3
        assert calls[0].headers["user-agent"].startswith("OpenAudio/")
        assert calls[0].headers["accept"] == "*/*"
        assert delays == [0.5, 2.5]

    asyncio.run(scenario())


def test_http_client_retry_jitter_and_max_backoff():
    async def scenario():
        delays: list[float] = []
        values = iter([1.0, 0.0])

        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(503, request=request)

        async def fake_sleep(delay: float) -> None:
            delays.append(delay)

        async with HttpClient(
            transport=httpx.MockTransport(handler),
            max_retries=2,
            retry_backoff=1.0,
            retry_max_backoff=2.0,
            retry_jitter=0.5,
            sleep=fake_sleep,
            random_source=lambda: next(values),
        ) as client:
            response = await client.get("https://api.example.com/data")

        assert response.status_code == 503
        assert delays == [1.5, 1.0]

    asyncio.run(scenario())


def test_http_client_does_not_retry_non_idempotent_requests_by_default():
    async def scenario():
        calls = 0

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            if calls <= 2:
                return httpx.Response(503, request=request)
            return httpx.Response(200, request=request)

        async with HttpClient(
            transport=httpx.MockTransport(handler),
            max_retries=2,
            retry_backoff=0,
        ) as client:
            response = await client.post("https://api.example.com/data")
            assert response.status_code == 503
            assert calls == 1

            retried = await client.post(
                "https://api.example.com/data", retries=1
            )
            assert retried.status_code == 200
            assert calls == 3

        with pytest.raises(RuntimeError, match="closed"):
            await client.get("https://api.example.com/data")

    asyncio.run(scenario())


def test_http_client_retries_transport_errors_and_raises_when_exhausted():
    async def scenario():
        calls = 0

        async def recovering(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise httpx.ConnectError("offline", request=request)
            return httpx.Response(200, request=request)

        async with HttpClient(
            transport=httpx.MockTransport(recovering),
            max_retries=1,
            retry_backoff=0,
        ) as client:
            response = await client.get("https://api.example.com/retry")
            assert response.status_code == 200
            assert calls == 2

        async def always_fails(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("slow", request=request)

        async with HttpClient(
            transport=httpx.MockTransport(always_fails),
            max_retries=1,
            retry_backoff=0,
        ) as client:
            with pytest.raises(httpx.ReadTimeout):
                await client.get("https://api.example.com/slow")

    asyncio.run(scenario())


def test_http_client_bounds_concurrency_per_host_not_globally():
    async def scenario():
        release = asyncio.Event()
        all_started = asyncio.Event()
        active: Counter[str] = Counter()
        peak: Counter[str] = Counter()

        async def handler(request: httpx.Request) -> httpx.Response:
            host = request.url.host
            active[host] += 1
            peak[host] = max(peak[host], active[host])
            if sum(active.values()) == 4:
                all_started.set()
            try:
                await release.wait()
                return httpx.Response(200, request=request)
            finally:
                active[host] -= 1

        async with HttpClient(
            transport=httpx.MockTransport(handler),
            max_concurrency_per_host=2,
        ) as client:
            tasks = [
                asyncio.create_task(
                    client.get(f"https://{host}.example.com/data")
                )
                for host in ("one", "two")
                for _ in range(2)
            ]
            try:
                await asyncio.wait_for(all_started.wait(), timeout=1)
            finally:
                release.set()
            responses = await asyncio.gather(*tasks)

        assert [response.status_code for response in responses] == [200] * 4
        assert peak == Counter({"one.example.com": 2, "two.example.com": 2})
        assert sum(active.values()) == 0

    asyncio.run(scenario())


def test_http_client_sends_base_url_and_manages_cookies(tmp_path):
    async def scenario():
        seen: list[tuple[str, str | None]] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            seen.append((str(request.url), request.headers.get("cookie")))
            if request.url.path == "/set":
                return httpx.Response(
                    200,
                    headers={"Set-Cookie": "session=from-response; Path=/"},
                    request=request,
                )
            return httpx.Response(200, text="ok", request=request)

        cookie_file = tmp_path / "cookies.txt"
        future = 4_000_000_000
        cookie_file.write_text(
            "\n".join(
                [
                    "# Netscape HTTP Cookie File",
                    f".example.com\tTRUE\t/\tFALSE\t{future}\tpre\tone",
                    ".example.com\tTRUE\t/\tFALSE\t1\texpired\ttwo",
                ]
            ),
            encoding="utf-8",
        )

        async with HttpClient(
            base_url="https://api.example.com",
            transport=httpx.MockTransport(handler),
            cookies={"initial": "zero"},
            max_retries=0,
        ) as client:
            loaded = client.load_cookie_file(cookie_file)
            client.set_cookie("extra", "two", domain="api.example.com")
            assert loaded == 1
            assert client.set_cookies(httpx.Cookies({"jar": "cookie"})) is None

            await client.get("/set")
            await client.get("/check")

            assert client.cookies.get("session") == "from-response"
            assert client.cookies.get("extra") == "two"
            assert seen[0][0] == "https://api.example.com/set"
            cookie_header = seen[1][1] or ""
            assert "session=from-response" in cookie_header
            assert "pre=one" in cookie_header
            assert "extra=two" in cookie_header
            assert "expired=two" not in cookie_header

            client.clear_cookies()
            assert len(client.cookies) == 0

    asyncio.run(scenario())


def test_http_client_cookies_from_injected_jar_are_copied():
    cookies = httpx.Cookies({"a": "1"})
    client = HttpClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, request=request)
        ),
        cookies=cookies,
    )
    client.set_cookie("b", "2")
    assert "b" not in cookies
    asyncio.run(client.aclose())


def test_http_client_convenience_methods_and_status_errors():
    async def scenario():
        async def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/json":
                return httpx.Response(200, json={"hello": "world"}, request=request)
            if request.url.path == "/text":
                return httpx.Response(200, text="plain", request=request)
            if request.url.path == "/bytes":
                return httpx.Response(200, content=b"bytes", request=request)
            return httpx.Response(404, request=request)

        async with HttpClient(
            transport=httpx.MockTransport(handler),
            max_retries=0,
        ) as client:
            assert await client.get_json("https://api.example.com/json") == {
                "hello": "world"
            }
            assert await client.get_text("https://api.example.com/text") == "plain"
            assert await client.get_bytes("https://api.example.com/bytes") == b"bytes"
            missing = await client.get("https://api.example.com/missing")
            assert missing.status_code == 404
            with pytest.raises(httpx.HTTPStatusError):
                await client.get_json("https://api.example.com/missing")

    asyncio.run(scenario())


def test_http_client_cancellation_token_aborts_request_and_retry_wait():
    async def scenario():
        token = CancellationToken()
        token.cancel()
        calls = 0

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, request=request)

        async with HttpClient(
            transport=httpx.MockTransport(handler),
        ) as client:
            with pytest.raises(OperationCancelled):
                await client.get("https://api.example.com/cancelled", token=token)
            assert calls == 0

        retry_token = CancellationToken()

        async def stopping(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            retry_token.cancel()
            return httpx.Response(503, request=request)

        async with HttpClient(
            transport=httpx.MockTransport(stopping),
            max_retries=2,
            retry_backoff=1.0,
        ) as client:
            with pytest.raises(OperationCancelled):
                await client.get(
                    "https://api.example.com/stop", token=retry_token
                )
        assert calls == 1

    asyncio.run(scenario())


def test_http_client_config_validation_and_injected_client_not_owned():
    with pytest.raises(ValueError, match="timeout"):
        HttpClientConfig(timeout=0)
    with pytest.raises(ValueError, match="max_retries"):
        HttpClientConfig(max_retries=-1)
    with pytest.raises(ValueError, match="retry_jitter"):
        HttpClientConfig(retry_jitter=2)
    with pytest.raises(ValueError, match="user_agent"):
        HttpClientConfig(user_agent=" ")

    external = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, request=request)
        )
    )

    async def scenario():
        client = HttpClient(client=external)
        response = await client.get("https://api.example.com/")
        assert response.status_code == 200
        assert client.closed is False
        await client.aclose()
        assert client.closed is True
        assert external.is_closed is False
        await external.aclose()
        await client.aclose()

    asyncio.run(scenario())


def test_http_client_accepts_relative_urls_and_extra_headers():
    async def scenario():
        seen: list[httpx.Request] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(200, request=request)

        async with HttpClient(
            config=HttpClientConfig(
                base_url="https://api.example.com",
            ),
            transport=httpx.MockTransport(handler),
            headers={"x-test": "yes"},
        ) as client:
            await client.head("relative")
            await client.options("/options")
            await client.put("/put")
            await client.patch("/patch")
            await client.delete("/delete")

        assert [request.method for request in seen] == [
            "HEAD",
            "OPTIONS",
            "PUT",
            "PATCH",
            "DELETE",
        ]
        assert str(seen[0].url) == "https://api.example.com/relative"
        assert seen[0].headers["x-test"] == "yes"

    asyncio.run(scenario())
