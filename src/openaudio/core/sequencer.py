from pathlib import Path

from openaudio.core.models import DownloadOptions, TrackMetadata
from openaudio.utils.formatting import pad_number, sanitize_filename

DEFAULT_TEMPLATE = "{index:03d} - {title} - {artist}"

class Sequencer:

    @classmethod
    def _format_stem(
        cls,
        track: TrackMetadata,
        options: DownloadOptions,
        total_tracks: int = 1,
        index: int = 1,
    ) -> str:
        artist_clean = sanitize_filename(track.primary_artist)
        title_clean = sanitize_filename(track.title)
        album_clean = sanitize_filename(track.album)
        padded_idx = pad_number(index, total_tracks, min_digits=3)
        fallback = f"{padded_idx} - {title_clean} - {artist_clean}"

        if not options.sequential_naming:
            return f"{title_clean} - {artist_clean}"

        template = options.naming_template or DEFAULT_TEMPLATE
        try:
            stem = template.format(
                index=index,
                index_padded=padded_idx,
                track_number=track.track_number,
                title=title_clean,
                artist=artist_clean,
                album_artist=sanitize_filename(track.album_artist or track.primary_artist),
                album=album_clean,
                year=track.release_year or "",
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

        filename = cls.generate_filename(track, options, total_tracks=total_tracks, index=index)
        return target_dir / filename
