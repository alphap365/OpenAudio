"""M3U8 playlist export for multi-track downloads."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path

from openaudio.domain.models import PlaylistInfo, TrackMetadata
from openaudio.utils.formatting import sanitize_filename


def _single_line(value: str | None) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or ""))
    return text.strip()


def write_m3u8(
    destination: Path,
    entries: Sequence[tuple[TrackMetadata, Path]],
    *,
    base_dir: Path | None = None,
) -> Path | None:
    """Write an extended M3U playlist; entries outside base_dir stay absolute."""
    if not entries:
        return None

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    root = (
        Path(base_dir).resolve()
        if base_dir is not None
        else destination.parent.resolve()
    )

    lines = ["#EXTM3U"]
    for track, path in entries:
        track_path = Path(path)
        try:
            display_path = track_path.resolve().relative_to(root).as_posix()
        except ValueError:
            display_path = str(track_path.resolve())
        duration = round(track.duration_seconds or 0)
        label = f"{_single_line(track.artist_str)} - {_single_line(track.title)}".strip(
            " -"
        )
        lines.append(f"#EXTINF:{duration},{label}")
        lines.append(_single_line(display_path))

    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return destination


def write_playlist_m3u8(
    playlist: PlaylistInfo,
    output_paths: Mapping[int, Path],
    directory: Path,
) -> Path | None:
    """Write ``<playlist>.m3u8`` using 1-based track indices in ``output_paths``."""
    entries = []
    for index in sorted(output_paths):
        track_index = int(index) - 1
        if not 0 <= track_index < len(playlist.tracks):
            continue
        path = Path(output_paths[index])
        if not path.is_file():
            continue
        entries.append((playlist.tracks[track_index], path))
    if not entries:
        return None

    filename = f"{sanitize_filename(playlist.title or 'playlist')}.m3u8"
    return write_m3u8(Path(directory) / filename, entries, base_dir=Path(directory))
