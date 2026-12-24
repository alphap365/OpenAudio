"""Download tab: metadata resolution, workers, and progress."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep
from typing import TYPE_CHECKING, Any

from textual import work
from textual.containers import Vertical
from textual.widgets import Button, Label, ProgressBar

from openaudio.domain.models import DownloadProgress, PlaylistInfo, TrackStatus
from openaudio.download.downloader import DownloadCancelled
from openaudio.download.m3u import write_playlist_m3u8
from openaudio.download.pipeline import DownloadPipeline
from openaudio.download.sequencer import FilenameCollisionCoordinator
from openaudio.utils.formatting import sanitize_filename

from .widgets import ActionDialog, FilenameConflictScreen

if TYPE_CHECKING:
    from .app import OpenAudioApp

logger = logging.getLogger(__name__)


class DownloadTabMixin:
    def start_download_task(
        self: OpenAudioApp, query_or_url: str, playlist_info: PlaylistInfo | None = None
    ) -> None:
        if self.is_downloading:
            return

        self.is_downloading = True
        self.download_cancel_event = threading.Event()
        self.download_pause_event = threading.Event()
        self.query_one("#btn-pause-download", Button).disabled = False
        self.query_one("#btn-pause-download", Button).label = "PAUSE"
        self.query_one("#btn-cancel-download", Button).disabled = False
        self.query_one("#download-entry").add_class("hidden")
        self.query_one("#download-controls").remove_class("hidden")

        monitor = self.query_one("#download-monitor", Vertical)
        monitor.remove_class("hidden")

        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        t_prog = self.query_one("#track-progress", ProgressBar)
        b_prog = self.query_one("#batch-progress", ProgressBar)

        self._set_activity("FETCHING METADATA")
        title_lbl.update("FETCHING METADATA")
        info_lbl.update(f"{query_or_url}")
        metrics_lbl.update("")
        self.query_one("#monitor-counter", Label).update("")
        self.query_one("#track-percent", Label).update("0%")
        self.query_one("#batch-percent", Label).update("0%")
        self.query_one("#track-speed", Label).update("")
        self.query_one("#track-eta", Label).update("")
        self.query_one("#batch-label", Label).update("Preparing queue...")
        self.query_one("#metrics-label", Label).tooltip = None
        t_prog.update(progress=0)
        b_prog.update(progress=0)

        self.run_download_worker(query_or_url, playlist_info)

    def toggle_download_pause(self: OpenAudioApp) -> None:
        pause_event = self.download_pause_event
        if not self.is_downloading or pause_event is None:
            return
        button = self.query_one("#btn-pause-download", Button)
        if pause_event.is_set():
            pause_event.clear()
            button.label = "PAUSE"
            self._set_activity("RESUMING")
        else:
            pause_event.set()
            button.label = "RESUME"
            self._set_activity("PAUSED")

    def cancel_download_task(self: OpenAudioApp) -> None:
        cancel_event = self.download_cancel_event
        if not self.is_downloading or cancel_event is None:
            return
        cancel_event.set()
        if self.download_pause_event is not None:
            self.download_pause_event.clear()
        self.query_one("#btn-cancel-download", Button).disabled = True
        self.query_one("#btn-pause-download", Button).disabled = True
        self._set_activity("CANCELLING")

    def _set_download_controls_idle(self: OpenAudioApp) -> None:
        self.query_one("#btn-pause-download", Button).disabled = True
        self.query_one("#btn-pause-download", Button).label = "PAUSE"
        self.query_one("#btn-cancel-download", Button).disabled = True
        self.query_one("#download-controls").add_class("hidden")
        self.query_one("#download-entry").remove_class("hidden")
        self.download_cancel_event = None
        self.download_pause_event = None

    def push_dialog_from_thread(
        self: OpenAudioApp,
        dialog: ActionDialog,
        callback: Callable[[str | None], None],
    ) -> None:
        self._call_ui(self.push_screen, dialog, callback)

    @work(thread=True)
    def run_download_worker(
        self: OpenAudioApp, query_or_url: str, playlist_info: PlaylistInfo | None = None
    ) -> None:
        opts = replace(
            self.download_options,
            cancel_event=self.download_cancel_event,
            pause_event=self.download_pause_event,
        )
        collision_coordinator = FilenameCollisionCoordinator()

        def prompt_filename_collision(path: Path, allow_replace: bool) -> str:
            response = threading.Event()
            result: dict[str, str] = {}

            def on_resolved(action: str | None) -> None:
                result["action"] = action or "skip"
                response.set()

            if self._shutting_down or not self.is_running:
                return "skip"
            self.push_dialog_from_thread(
                FilenameConflictScreen(path.name, allow_replace),
                on_resolved,
            )
            while not response.wait(0.1):
                if (
                    self._shutting_down
                    or not self.is_running
                    or (
                        self.download_cancel_event is not None
                        and self.download_cancel_event.is_set()
                    )
                ):
                    return "skip"
            return result["action"]

        try:
            if playlist_info is None:
                resolve_kwargs: dict[str, Any] = {
                    "spotify_client_id": self.config.get("spotify_client_id", ""),
                    "spotify_client_secret": self.config.get(
                        "spotify_client_secret", ""
                    ),
                    "search_source": self.active_search_source,
                }
                if opts.cookie_file:
                    resolve_kwargs["cookie_file"] = opts.cookie_file
                playlist_info = DownloadPipeline.resolve_input(
                    query_or_url,
                    **resolve_kwargs,
                )

            total_tracks = len(playlist_info.tracks)
            folder_name = playlist_info.title if total_tracks > 1 else ""

            if not playlist_info.tracks:
                raise RuntimeError(
                    "No playable tracks were found for that link or search."
                )

            self._call_ui(self._on_metadata_resolved, playlist_info)
            if self.auto_save_playlists and playlist_info.source_type in {
                "spotify_playlist",
                "spotify_album",
                "spotify_artist",
                "youtube_playlist",
                "bandcamp_playlist",
                "soundcloud_playlist",
            }:
                try:
                    self._get_library().save_online_playlist(playlist_info)
                except Exception as exc:
                    logger.exception("Could not save online playlist metadata")
                    self._call_ui(
                        self._set_library_status,
                        f"PLAYLIST INDEX ERROR: {exc}",
                        error=True,
                    )

            concurrency = max(1, min(5, getattr(opts, "concurrent_downloads", 3)))

            success_count = 0
            skipped_count = 0
            cancelled_count = 0
            failed_count = 0
            completed_count = 0
            active_tracks: dict[int, DownloadProgress] = {}
            output_paths: dict[int, Path] = {}
            failures: list[str] = []
            active_lock = threading.Lock()
            last_ui_update = 0.0

            def make_callback(track_idx: int):
                def cb(p: DownloadProgress):
                    nonlocal last_ui_update
                    now = monotonic()
                    with active_lock:
                        active_tracks[track_idx] = p
                        act_count = len(active_tracks)
                        curr_done = completed_count
                        ongoing_tracks = [
                            (idx, progress)
                            for idx, progress in active_tracks.items()
                            if progress.status
                            not in (
                                TrackStatus.COMPLETED,
                                TrackStatus.SKIPPED,
                                TrackStatus.CANCELLED,
                                TrackStatus.FAILED,
                            )
                        ]
                        display_progress = (
                            min(ongoing_tracks, key=lambda item: item[0])[1]
                            if ongoing_tracks
                            else p
                        )
                        should_update = (
                            p.status != TrackStatus.DOWNLOADING
                            or now - last_ui_update >= 0.2
                        )
                        if should_update:
                            last_ui_update = now
                            self._call_ui(
                                self._update_progress_ui,
                                display_progress,
                                act_count,
                                curr_done,
                            )

                return cb

            def download_one(item: tuple) -> bool:
                nonlocal success_count, skipped_count, cancelled_count
                nonlocal failed_count, completed_count
                idx, track = item
                outcome = TrackStatus.FAILED
                last_status: TrackStatus | None = None
                failure_message = ""
                update_progress = make_callback(idx)

                def progress_callback(progress: DownloadProgress) -> None:
                    nonlocal last_status, failure_message
                    last_status = progress.status
                    if progress.error_message:
                        failure_message = progress.error_message
                    update_progress(progress)

                try:
                    while (
                        opts.pause_event is not None
                        and opts.pause_event.is_set()
                        and not (opts.cancel_event and opts.cancel_event.is_set())
                    ):
                        sleep(0.1)
                    if opts.cancel_event is not None and opts.cancel_event.is_set():
                        raise DownloadCancelled("Download cancelled by user")
                    output_path = DownloadPipeline.process_track(
                        track,
                        opts,
                        folder_name=folder_name,
                        total_tracks=total_tracks,
                        index=idx,
                        progress_callback=progress_callback,
                        collision_coordinator=collision_coordinator,
                        collision_prompt=prompt_filename_collision,
                    )
                    with active_lock:
                        output_paths[idx] = output_path
                    if self.auto_index_downloads:
                        try:
                            self._get_library().add_track(track, output_path)
                        except DownloadCancelled as exc:
                            outcome = TrackStatus.CANCELLED
                            failure_message = str(exc)
                            update_progress(
                                DownloadProgress(
                                    current_track_idx=idx,
                                    total_tracks=total_tracks,
                                    track_title=track.title,
                                    status=TrackStatus.CANCELLED,
                                    error_message=failure_message,
                                )
                            )
                        except Exception as exc:
                            logger.exception("Downloaded track could not be indexed")
                            self._call_ui(
                                self._set_library_status,
                                f"DOWNLOAD SAVED; LIBRARY INDEX FAILED: {exc}",
                                error=True,
                            )
                    if last_status in (TrackStatus.SKIPPED, TrackStatus.FAILED):
                        outcome = last_status
                    else:
                        outcome = TrackStatus.COMPLETED
                except DownloadCancelled as exc:
                    outcome = TrackStatus.CANCELLED
                    failure_message = str(exc)
                    update_progress(
                        DownloadProgress(
                            current_track_idx=idx,
                            total_tracks=total_tracks,
                            track_title=track.title,
                            status=TrackStatus.CANCELLED,
                            error_message=failure_message,
                        )
                    )
                except Exception as exc:
                    failure_message = str(exc)
                    failure = DownloadProgress(
                        current_track_idx=idx,
                        total_tracks=total_tracks,
                        track_title=track.title,
                        status=TrackStatus.FAILED,
                        error_message=failure_message,
                    )
                    update_progress(failure)
                finally:
                    with active_lock:
                        active_tracks.pop(idx, None)
                        completed_count += 1
                        if outcome == TrackStatus.COMPLETED:
                            success_count += 1
                        elif outcome == TrackStatus.SKIPPED:
                            skipped_count += 1
                        elif outcome == TrackStatus.CANCELLED:
                            cancelled_count += 1
                        else:
                            failed_count += 1
                            failures.append(
                                f"{track.title}: {failure_message or 'Unknown error'}"
                            )
                        curr_done = completed_count
                        active_count = len(active_tracks)
                    self._call_ui(
                        self._update_batch_progress,
                        curr_done,
                        total_tracks,
                        active_count,
                    )
                return outcome == TrackStatus.COMPLETED

            track_items = list(enumerate(playlist_info.tracks, 1))

            if total_tracks <= 1 or concurrency <= 1:
                for item in track_items:
                    download_one(item)
            else:
                with ThreadPoolExecutor(max_workers=concurrency) as executor:
                    list(executor.map(download_one, track_items))

            if opts.save_m3u and total_tracks > 1:
                try:
                    target_dir = opts.output_dir
                    if folder_name:
                        target_dir = target_dir / sanitize_filename(folder_name)
                    with active_lock:
                        paths = dict(output_paths)
                    write_playlist_m3u8(playlist_info, paths, target_dir)
                except Exception:
                    logger.exception("Could not write M3U playlist")

            self._call_ui(
                self._on_download_complete,
                success_count,
                total_tracks,
                opts.output_dir,
                skipped_count,
                failed_count,
                failures,
                cancelled_count,
            )

        except Exception as e:
            self._call_ui(self._on_download_error, str(e))
        finally:
            self.is_downloading = False

    def _on_metadata_resolved(self: OpenAudioApp, playlist: PlaylistInfo) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        self._set_activity("MATCHING & DOWNLOADING")
        title_lbl.update(
            "MULTI-TRACK DOWNLOAD"
            if len(playlist.tracks) > 1
            else "SINGLE-TRACK DOWNLOAD"
        )
        info_lbl.update(f"{playlist.title} - {playlist.author}")
        self.query_one("#monitor-counter", Label).update(
            f"0 / {len(playlist.tracks)} DONE"
        )
        self._update_batch_progress(0, len(playlist.tracks))

    def _update_progress_ui(
        self: OpenAudioApp,
        prog: DownloadProgress,
        active_count: int = 1,
        completed: int = 0,
    ) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        t_prog = self.query_one("#track-progress", ProgressBar)

        status_str = prog.status.value.upper()
        if active_count > 1 and prog.status in (
            TrackStatus.COMPLETED,
            TrackStatus.SKIPPED,
            TrackStatus.CANCELLED,
            TrackStatus.FAILED,
        ):
            status_str = "DOWNLOADING"
        self._set_activity(status_str)

        title_lbl.update(
            "MULTI-TRACK DOWNLOAD" if prog.total_tracks > 1 else "SINGLE-TRACK DOWNLOAD"
        )

        if prog.track_title:
            info_lbl.update(
                f"TRACK {prog.current_track_idx}/{prog.total_tracks} · "
                f"{prog.track_title}"
            )

        track_percent = max(0.0, min(100.0, prog.download_percent))
        self.query_one("#track-percent", Label).update(f"{track_percent:.0f}%")
        self.query_one("#track-speed", Label).update(prog.speed_str or "—")
        self.query_one("#track-eta", Label).update(
            f"ETA {prog.eta_str}" if prog.eta_str else ""
        )
        self._update_batch_progress(completed, prog.total_tracks, active_count)

        metrics = []
        if prog.speed_str:
            metrics.append(prog.speed_str)
        if prog.eta_str:
            metrics.append(f"ETA: {prog.eta_str}")
        metrics_lbl.update(" | ".join(metrics))

        t_prog.update(progress=track_percent)

    def _update_batch_progress(
        self: OpenAudioApp, current: int, total: int, active_count: int = 0
    ) -> None:
        b_prog = self.query_one("#batch-progress", ProgressBar)
        if total > 0:
            pct = current / total * 100.0
            b_prog.update(progress=pct)
            self.query_one("#batch-percent", Label).update(f"{pct:.0f}%")
            self.query_one("#monitor-counter", Label).update(
                f"{current} / {total} DONE"
            )
            queued_count = max(0, total - current - active_count)
            self.query_one("#batch-label", Label).update(
                f"{active_count} ACTIVE · {queued_count} QUEUED"
            )

    def _on_download_complete(
        self: OpenAudioApp,
        success: int,
        total: int,
        out_dir: Path,
        skipped: int = 0,
        failed: int | None = None,
        failures: list[str] | None = None,
        cancelled: int = 0,
    ) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        failed = max(0, total - success - skipped) if failed is None else failed
        self._update_batch_progress(total, total)
        if failed:
            if success or skipped:
                self._set_activity("PARTIAL")
                title_lbl.update("DOWNLOAD PARTIAL")
            else:
                self._set_activity("FAILED")
                title_lbl.update("DOWNLOAD FAILED")
            info_lbl.update(
                f"Saved: {success} / {total} tracks "
                f"({skipped} skipped, {failed} failed)"
            )
        elif cancelled:
            self._set_activity("CANCELLED")
            title_lbl.update("DOWNLOAD CANCELLED")
            info_lbl.update(
                f"Saved: {success} / {total} tracks "
                f"({skipped} skipped, {cancelled} cancelled)"
            )
        elif skipped:
            self._set_activity("COMPLETE")
            title_lbl.update("DOWNLOAD COMPLETE")
            info_lbl.update(f"Saved: {success} / {total} tracks ({skipped} skipped)")
        else:
            self._set_activity("COMPLETE")
            title_lbl.update("DOWNLOAD COMPLETE")
            info_lbl.update(f"Saved: {success} / {total} tracks")
        metrics_lbl.update(f"Saved to: {out_dir}")
        failure_details = failures or []
        if failure_details:
            metrics_lbl.update(f"Saved to: {out_dir} (hover for failure details)")
            tooltip = "\n".join(failure_details[:5])
            if len(failure_details) > 5:
                tooltip += f"\n+ {len(failure_details) - 5} more"
            metrics_lbl.tooltip = tooltip
        else:
            metrics_lbl.tooltip = None
        summary = f"{success} saved - {skipped} skipped"
        if cancelled:
            summary += f" - {cancelled} cancelled"
        summary += f" - {failed} failed"
        self.query_one("#batch-label", Label).update(summary)
        self._set_download_controls_idle()
        self.refresh_library_table()

    def _on_download_error(self: OpenAudioApp, err_msg: str) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        self._set_activity("FAILED")
        title_lbl.update("ERROR")
        info_lbl.update(f"{err_msg}")
        metrics_lbl.update("")
        self._set_download_controls_idle()
