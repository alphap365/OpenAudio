"""Deterministic fake audio downloader for pipeline and UI tests."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from openaudio.core.models import (
    DownloadOptions,
    DownloadProgress,
    TrackMetadata,
    TrackStatus,
)
from openaudio.domain.errors import DownloadError


@dataclass
class FakeDownloadCall:
    track: TrackMetadata
    dest_path: Path
    options: DownloadOptions
    stream_url: str | None
    track_index: int
    total_tracks: int


@dataclass
class FakeDownloader:
    """Write placeholder files and record every download boundary call."""

    payload: bytes = b"fake-audio"
    failures_remaining: int = 0
    error: Exception | None = None
    calls: list[FakeDownloadCall] = field(default_factory=list)

    def download_audio(
        self,
        track: TrackMetadata,
        dest_path: Path | str,
        options: DownloadOptions,
        stream_url: str | None = None,
        progress_callback: Callable[[DownloadProgress], None] | None = None,
        track_index: int = 1,
        total_tracks: int = 1,
    ) -> Path:
        destination = Path(dest_path)
        self.calls.append(
            FakeDownloadCall(
                track=track,
                dest_path=destination,
                options=options,
                stream_url=stream_url,
                track_index=track_index,
                total_tracks=total_tracks,
            )
        )
        if self.failures_remaining > 0:
            self.failures_remaining -= 1
            raise self.error or DownloadError(
                f"Fake download failed for {track.title}"
            )

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(self.payload)
        if progress_callback is not None:
            progress_callback(
                DownloadProgress(
                    current_track_idx=track_index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.DOWNLOADING,
                    download_percent=50.0,
                    output_path=destination,
                )
            )
            progress_callback(
                DownloadProgress(
                    current_track_idx=track_index,
                    total_tracks=total_tracks,
                    track_title=track.title,
                    status=TrackStatus.COMPLETED,
                    download_percent=100.0,
                    output_path=destination,
                )
            )
        return destination
