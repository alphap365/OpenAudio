"""Unit tests for cover-art fetching and decoding."""

from io import BytesIO

import pytest
import requests
from PIL import Image

from openaudio.ui.tui import artwork


def _png_bytes(color=(255, 0, 0), size=(60, 60)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def test_decode_cover_returns_rgb_image_detached_from_source():
    image = artwork.decode_cover(_png_bytes())

    assert image.mode == "RGB"
    assert image.size == (60, 60)
    # Pixel data stays usable after decode_cover returns (source is closed).
    assert image.getpixel((0, 0)) == (255, 0, 0)


def test_decode_cover_downscales_large_images():
    image = artwork.decode_cover(_png_bytes(size=(1200, 400)))

    assert image.size == (600, 200)


def test_decode_cover_rejects_undecodable_bytes():
    with pytest.raises(artwork.CoverArtError):
        artwork.decode_cover(b"this is not an image")


def test_placeholder_cover_is_gradient_with_disc():
    image = artwork.placeholder_cover()

    assert image.mode == "RGB"
    assert image.size == (300, 300)
    corner = image.getpixel((2, 2))
    assert corner[0] < 0x30
    # On the disc ring (radius 100, hole 25): brighter disc grey, not the hole.
    assert image.getpixel((150, 80)) == (0x4A, 0x4A, 0x4A)
    assert image.getpixel((150, 150)) == (0x16, 0x16, 0x16)


class _FakeResponse:
    def __init__(self, content: bytes):
        self.content = content

    def raise_for_status(self):
        pass


def test_fetch_cover_bytes_returns_payload(monkeypatch):
    seen = {}

    def fake_get(url, timeout, headers):
        seen["url"] = url
        seen["headers"] = headers
        return _FakeResponse(b"image-bytes")

    monkeypatch.setattr(artwork.requests, "get", fake_get)

    assert artwork.fetch_cover_bytes("https://example.com/cover.jpg") == b"image-bytes"
    assert seen["url"] == "https://example.com/cover.jpg"
    assert "OpenAudio" in seen["headers"]["User-Agent"]


def test_fetch_cover_bytes_rejects_non_http_urls(monkeypatch):
    def fail_get(*args, **kwargs):
        raise AssertionError("requests.get must not be called")

    monkeypatch.setattr(artwork.requests, "get", fail_get)

    with pytest.raises(artwork.CoverArtError):
        artwork.fetch_cover_bytes("file:///etc/passwd")


def test_fetch_cover_bytes_rejects_empty_and_oversized(monkeypatch):
    monkeypatch.setattr(
        artwork.requests, "get", lambda *a, **kw: _FakeResponse(b"")
    )
    with pytest.raises(artwork.CoverArtError):
        artwork.fetch_cover_bytes("https://example.com/empty.jpg")

    monkeypatch.setattr(
        artwork.requests,
        "get",
        lambda *a, **kw: _FakeResponse(b"x" * (artwork.MAX_COVER_BYTES + 1)),
    )
    with pytest.raises(artwork.CoverArtError):
        artwork.fetch_cover_bytes("https://example.com/huge.jpg")


def test_fetch_cover_bytes_wraps_request_errors(monkeypatch):
    def failing_get(*args, **kwargs):
        raise requests.ConnectionError("boom")

    monkeypatch.setattr(artwork.requests, "get", failing_get)

    with pytest.raises(artwork.CoverArtError):
        artwork.fetch_cover_bytes("https://example.com/cover.jpg")
