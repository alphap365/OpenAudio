import threading
from collections.abc import Callable
from pathlib import Path

from openaudio.domain.models import DownloadOptions, TrackMetadata
from openaudio.utils.formatting import pad_number, sanitize_filename

DEFAULT_TEMPLATE = "{title}"


class FilenameCollisionCoordinator:
    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._reserved: set[str] = set()
        self._active: set[str] = set()

    @staticmethod
    def _key(path: Path) -> str:
        return str(path.resolve()).casefold()

    def _duplicate_path(self, path: Path) -> Path:
        duplicate_number = 2
        while True:
            candidate = path.with_name(f"{path.stem} ({duplicate_number}){path.suffix}")
            key = self._key(candidate)
            if key not in self._reserved and not candidate.exists():
                return candidate
            duplicate_number += 1

    def reserve(
        self,
        path: Path,
        overwrite: bool,
        ask: Callable[[Path, bool], str],
    ) -> Path | None:
        with self._condition:
            key = self._key(path)
            while key in self._active:
                self._condition.wait()

            if path.exists() or key in self._reserved:
                action = ask(path, overwrite)
                if action == "skip":
                    return None
                if action == "duplicate":
                    path = self._duplicate_path(path)
                elif action != "replace" or not overwrite:
                    raise ValueError(f"Invalid filename collision action: {action}")

            key = self._key(path)
            self._reserved.add(key)
            self._active.add(key)
            return path

    def release(self, path: Path, *, discard_reservation: bool = False) -> None:
        with self._condition:
            key = self._key(path)
            if key not in self._active:
                raise RuntimeError(f"Filename reservation is not active: {path}")
            self._active.remove(key)
            if discard_reservation:
                # A failed download produced no file, so the filename should
                # be reusable by later tracks instead of forcing a duplicate.
                self._reserved.discard(key)
            self._condition.notify_all()


class Sequencer:
    @classmethod
    def _format_stem(
        cls,
        track: TrackMetadata,
        options: DownloadOptions,
        total_tracks: int = 1,
        index: int = 1,
    ) -> str:
        artist_clean = sanitize_filename(track.artist_str)
        title_clean = sanitize_filename(track.title)
        album_clean = sanitize_filename(track.album)
        padded_idx = pad_number(index, total_tracks, min_digits=3)
        fallback = title_clean

        if not options.sequential_naming:
            return title_clean

        template = options.naming_template or DEFAULT_TEMPLATE
        try:
            stem = template.format(
                index=index,
                index_padded=padded_idx,
                track_number=track.track_number,
                track_number_padded=pad_number(
                    track.track_number or 1,
                    track.total_tracks or 1,
                    min_digits=2,
                ),
                total_tracks=track.total_tracks or 1,
                disc_number=track.disc_number or 1,
                title=title_clean,
                artist=artist_clean,
                album_artist=sanitize_filename(
                    track.album_artist or track.primary_artist
                ),
                album=album_clean,
                year=track.release_year or "",
                genre=sanitize_filename(track.genre) if track.genre else "",
                isrc=track.isrc or "",
                duration=round(track.duration_seconds or 0),
            )
        except (AttributeError, IndexError, KeyError, ValueError):
            stem = fallback

        return stem.strip() or fallback

    @classmethod
    def generate_filename(
        cls,
        track: TrackMetadata,
        options: DownloadOptions,
        total_tracks: int = 1,
        index: int = 1,
    ) -> str:
        ext = options.format.lower().lstrip(".")
        stem = cls._format_stem(track, options, total_tracks=total_tracks, index=index)

        suffix = f".{ext}"
        if stem.lower().endswith(suffix):
            stem = stem[: -len(suffix)]

        stem = sanitize_filename(stem, max_length=max(1, 180 - len(suffix)))
        return f"{stem}{suffix}"

    @classmethod
    def get_destination_path(
        cls,
        track: TrackMetadata,
        options: DownloadOptions,
        folder_name: str = "",
        total_tracks: int = 1,
        index: int = 1,
    ) -> Path:
        base_dir = options.output_dir

        if folder_name:
            clean_folder = sanitize_filename(folder_name)
            target_dir = base_dir / clean_folder
        else:
            target_dir = base_dir

        target_dir.mkdir(parents=True, exist_ok=True)

        filename = cls.generate_filename(
            track, options, total_tracks=total_tracks, index=index
        )
        return target_dir / filename
