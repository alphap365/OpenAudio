"""Local audio file metadata extraction for library scans."""

from __future__ import annotations

from pathlib import Path

from mutagen import File as MutagenFile

from openaudio.domain.models import TrackMetadata
from openaudio.library.schema import LibraryError


def _tag_text(tags: object, *keys: str) -> str:
    get = getattr(tags, "get", None)
    if not callable(get):
        return ""
    for key in keys:
        value = get(key)
        if isinstance(value, (list, tuple)):
            value = value[0] if value else ""
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _read_local_metadata(path: Path) -> tuple[TrackMetadata, int, int]:
    try:
        audio = MutagenFile(path, easy=True)
    except Exception as exc:
        raise LibraryError(f"Could not read audio metadata: {exc}") from exc
    if audio is None:
        raise LibraryError("Unsupported or invalid audio file")

    tags = audio.tags
    title = _tag_text(tags, "title") or path.stem
    artist_text = _tag_text(tags, "artist", "artists", "performer")
    artists = [part.strip() for part in artist_text.split(";") if part.strip()]
    if not artists and artist_text:
        artists = [artist_text]
    track_number = _tag_text(tags, "tracknumber")
    disc_number = _tag_text(tags, "discnumber")
    track_parts = track_number.split("/", 1)
    disc_parts = disc_number.split("/", 1)
    try:
        duration = float(audio.info.length) if audio.info else 0.0
    except (AttributeError, TypeError, ValueError):
        duration = 0.0

    metadata = TrackMetadata(
        title=title,
        artists=artists,
        album=_tag_text(tags, "album") or "Unknown Album",
        album_artist=_tag_text(tags, "albumartist") or (artists[0] if artists else ""),
        duration_seconds=duration,
        track_number=int(track_parts[0]) if track_parts[0].isdigit() else 1,
        total_tracks=(
            int(track_parts[1])
            if len(track_parts) == 2 and track_parts[1].isdigit()
            else 1
        ),
        disc_number=int(disc_parts[0]) if disc_parts[0].isdigit() else 1,
        release_year=_tag_text(tags, "date", "originaldate")[:4] or None,
        isrc=_tag_text(tags, "isrc") or None,
        genre=_tag_text(tags, "genre") or None,
        source_provider="local",
    )
    stat = path.stat()
    return metadata, stat.st_size, stat.st_mtime_ns


__all__ = ["_read_local_metadata", "_tag_text"]
