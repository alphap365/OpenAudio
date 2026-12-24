"""Album-cover fetching and decoding for the Stream tab.

Decoded PIL images are handed to the ``AlbumArt`` widget (see ``widgets``),
which uses textual-image to render them with the best terminal graphics
protocol available: Sixel or the Kitty/iTerm graphics protocol on supporting
terminals (full-resolution pixels), falling back to half-cell blocks on
terminals without graphics support.
"""

from __future__ import annotations

import base64
import binascii
from io import BytesIO
from pathlib import Path

import requests
from mutagen import File as MutagenFile
from mutagen import MutagenError
from mutagen.flac import Picture
from PIL import Image, ImageDraw, ImageOps

MAX_COVER_BYTES = 12 * 1024 * 1024
USER_AGENT = "OpenAudio (+https://github.com/alphap365/OpenAudio)"

# Displayed covers are at most a few hundred terminal cells across, so cap
# the decoded size to keep memory and protocol encoding cheap without
# visibly losing sharpness on graphics terminals.
MAX_COVER_SIZE: tuple[int, int] = (600, 600)
PLACEHOLDER_SIZE: tuple[int, int] = (300, 300)

_RESAMPLE = Image.Resampling.LANCZOS


class CoverArtError(RuntimeError):
    """Raised when a cover cannot be fetched or decoded."""


def fetch_cover_bytes(url: str, timeout: float = 8.0) -> bytes:
    """Download cover art, rejecting non-HTTP URLs and oversized payloads."""

    if not url.lower().startswith(("http://", "https://")):
        raise CoverArtError(f"Unsupported cover URL: {url!r}")

    try:
        response = requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise CoverArtError(f"Could not download cover art: {exc}") from exc

    data = response.content
    if not data:
        raise CoverArtError("Cover art response was empty")
    if len(data) > MAX_COVER_BYTES:
        raise CoverArtError("Cover art is too large")
    return data


def extract_embedded_cover(path: Path) -> bytes | None:
    """Read the embedded front-cover image from a local audio file."""

    try:
        audio = MutagenFile(path)
    except (MutagenError, OSError) as exc:
        raise CoverArtError(f"Could not read embedded cover art: {exc}") from exc
    if audio is None:
        return None

    pictures: list[object] = list(getattr(audio, "pictures", ()) or ())
    tags = audio.tags
    if tags is not None:
        getall = getattr(tags, "getall", None)
        if callable(getall):
            pictures.extend(getall("APIC"))

        get = getattr(tags, "get", None)
        if callable(get):
            pictures.extend(get("covr", ()) or ())
            encoded_pictures = get("metadata_block_picture", ()) or ()
            if isinstance(encoded_pictures, (str, bytes)):
                encoded_pictures = (encoded_pictures,)
            for encoded in encoded_pictures:
                try:
                    encoded_bytes = (
                        encoded.encode("ascii") if isinstance(encoded, str) else encoded
                    )
                    pictures.append(
                        Picture(base64.b64decode(encoded_bytes, validate=True))
                    )
                except (
                    binascii.Error,
                    MutagenError,
                    UnicodeEncodeError,
                    ValueError,
                ) as exc:
                    raise CoverArtError(
                        f"Could not decode embedded cover art: {exc}"
                    ) from exc

    ordered = sorted(
        pictures,
        key=lambda picture: getattr(picture, "type", None) != 3,
    )
    for picture in ordered:
        data = getattr(picture, "data", picture)
        if isinstance(data, (bytes, bytearray, memoryview)) and data:
            cover = bytes(data)
            if len(cover) > MAX_COVER_BYTES:
                raise CoverArtError("Embedded cover art is too large")
            return cover
    return None


def decode_cover(
    data: bytes, max_size: tuple[int, int] = MAX_COVER_SIZE
) -> Image.Image:
    """Decode cover bytes to an RGB PIL image downscaled to ``max_size``."""

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, ValueError) as exc:
        raise CoverArtError(f"Could not decode cover art: {exc}") from exc

    # ``convert`` may return an image still backed by the (now closed) source
    # bytes, so detach the pixel data before handing the image to a widget.
    image = image.copy()
    image.thumbnail(max_size, _RESAMPLE)
    return image


def placeholder_cover(size: tuple[int, int] = PLACEHOLDER_SIZE) -> Image.Image:
    """A quiet gradient placeholder used while art loads or is unavailable."""

    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        shade = 0x22 + int(0x10 * (y / max(1, height - 1)))
        draw.line([(0, y), (width, y)], fill=(shade, shade, shade))

    radius = min(width, height) // 3
    cx, cy = width // 2, height // 2
    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius],
        fill=(0x4A, 0x4A, 0x4A),
    )
    hole = radius // 4
    draw.ellipse(
        [cx - hole, cy - hole, cx + hole, cy + hole],
        fill=(0x16, 0x16, 0x16),
    )
    return image
