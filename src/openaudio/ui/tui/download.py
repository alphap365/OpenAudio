"""Download tab: metadata resolution, workers, and progress."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading
from time import monotonic
from typing import TYPE_CHECKING, Callable, Dict, List, Optional

from textual import work
from textual.containers import Vertical
from textual.widgets import Label, ProgressBar

from openaudio.core.models import DownloadProgress, PlaylistInfo, TrackStatus
from openaudio.core.pipeline import DownloadPipeline
from openaudio.core.sequencer import FilenameCollisionCoordinator

from .widgets import ActionDialog, FilenameConflictScreen

if TYPE_CHECKING:
    from .app import OpenAudioApp


class DownloadTabMixin:
    def start_download_task(
        self: "OpenAudioApp", query_or_url: str, playlist_info: Optional[PlaylistInfo] = None
    ) -> None:
        if self.is_downloading:
            return

        self.is_downloading = True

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

    def push_dialog_from_thread(
        self: "OpenAudioApp",
        dialog: ActionDialog,
        callback: Callable[[Optional[str]], None],
    ) -> None:
        self.call_from_thread(self.push_screen, dialog, callback)

    @work(thread=True)
    def run_download_worker(
        self: "OpenAudioApp", query_or_url: str, playlist_info: Optional[PlaylistInfo] = None
    ) -> None:
        opts = self.download_options
        collision_coordinator = FilenameCollisionCoordinator()

        def prompt_filename_collision(path: Path, allow_replace: bool) -> str:
            response = threading.Event()
            result: Dict[str, str] = {}

            def on_resolved(action: Optional[str]) -> None:
                result["action"] = action or "skip"
                response.set()

            self.push_dialog_from_thread(
                FilenameConflictScreen(path.name, allow_replace),
                on_resolved,
            )
            response.wait()
            return result["action"]

        try:
            if playlist_info is None:
                playlist_info = DownloadPipeline.resolve_input(
                    query_or_url,
                    spotify_client_id=self.config.get("spotify_client_id", ""),
                    spotify_client_secret=self.config.get("spotify_client_secret", ""),
                    search_source=self.active_search_source,
                )

            total_tracks = len(playlist_info.tracks)
            folder_name = playlist_info.title if total_tracks > 1 else ""

            if not playlist_info.tracks:
                raise RuntimeError("No playable tracks were found for that link or search.")

            self.app.call_from_thread(self._on_metadata_resolved, playlist_info)

            concurrency = max(1, min(5, getattr(opts, "concurrent_downloads", 3)))

            success_count = 0
            skipped_count = 0
            failed_count = 0
            completed_count = 0
            active_tracks: Dict[int, DownloadProgress] = {}
            failures: List[str] = []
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
                            self.app.call_from_thread(
                                self._update_progress_ui,
                                display_progress,
                                act_count,
                                curr_done,
                            )
                return cb

            def download_one(item: tuple) -> bool:
                nonlocal success_count, skipped_count, failed_count, completed_count
                idx, track = item
                outcome = TrackStatus.FAILED
                last_status: Optional[TrackStatus] = None
                failure_message = ""
                update_progress = make_callback(idx)

                def progress_callback(progress: DownloadProgress) -> None:
                    nonlocal last_status, failure_message
                    last_status = progress.status
                    if progress.error_message:
                        failure_message = progress.error_message
                    update_progress(progress)

                try:
                    DownloadPipeline.process_track(
                        track,
                        opts,
                        folder_name=folder_name,
                        total_tracks=total_tracks,
                        index=idx,
                        progress_callback=progress_callback,
                        collision_coordinator=collision_coordinator,
                        collision_prompt=prompt_filename_collision,
                    )
                    if last_status in (TrackStatus.SKIPPED, TrackStatus.FAILED):
                        outcome = last_status
                    else:
                        outcome = TrackStatus.COMPLETED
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
                        else:
                            failed_count += 1
                            failures.append(
                                f"{track.title}: {failure_message or 'Unknown error'}"
                            )
                        curr_done = completed_count
                        active_count = len(active_tracks)
                    self.app.call_from_thread(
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

            self.app.call_from_thread(
                self._on_download_complete,
                success_count,
                total_tracks,
                opts.output_dir,
                skipped_count,
                failed_count,
                failures,
            )

        except Exception as e:
            self.app.call_from_thread(self._on_download_error, str(e))
        finally:
            self.is_downloading = False

    def _on_metadata_resolved(self: "OpenAudioApp", playlist: PlaylistInfo) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        self._set_activity("MATCHING & DOWNLOADING")
        title_lbl.update(f"FOUND {len(playlist.tracks)} TRACK(S)")
        info_lbl.update(f"{playlist.title} - {playlist.author}")
        self.query_one("#monitor-counter", Label).update(
            f"0 / {len(playlist.tracks)}"
        )
        self._update_batch_progress(0, len(playlist.tracks))

    def _update_progress_ui(self: "OpenAudioApp", prog: DownloadProgress, active_count: int = 1, completed: int = 0) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        t_prog = self.query_one("#track-progress", ProgressBar)

        status_str = prog.status.value.upper()
        if active_count > 1 and prog.status in (
            TrackStatus.COMPLETED,
            TrackStatus.SKIPPED,
            TrackStatus.FAILED,
        ):
            status_str = "DOWNLOADING"
        self._set_activity(status_str)

        if active_count > 1:
            title_lbl.update(
                f"MULTI-DOWNLOAD [{completed}/{prog.total_tracks} DONE | {active_count} ACTIVE]"
            )
        elif prog.current_track_idx > 0 and prog.total_tracks > 0:
            title_lbl.update(f"TRACK [{prog.current_track_idx}/{prog.total_tracks}]")

        if prog.track_title:
            info_lbl.update(
                f"[{prog.current_track_idx}/{prog.total_tracks}] {prog.track_title}"
            )

        track_percent = max(0.0, min(100.0, prog.download_percent))
        self.query_one("#track-percent", Label).update(f"{track_percent:.0f}%")
        self.query_one("#track-speed", Label).update(prog.speed_str or "—")
        self.query_one("#track-eta", Label).update(
            f"ETA {prog.eta_str}" if prog.eta_str else ""
        )
        self.query_one("#monitor-counter", Label).update(
            f"{completed} / {prog.total_tracks}"
        )
        queued_count = max(0, prog.total_tracks - completed - active_count)
        self.query_one("#batch-label", Label).update(
            f"{completed} done - {active_count} active - {queued_count} queued"
        )

        metrics = []
        if active_count > 1:
            metrics.append(f"{active_count} active")
        if prog.speed_str:
            metrics.append(prog.speed_str)
        if prog.eta_str:
            metrics.append(f"ETA: {prog.eta_str}")
        metrics_lbl.update(" | ".join(metrics))

        t_prog.update(progress=track_percent)

    def _update_batch_progress(
        self: "OpenAudioApp", current: int, total: int, active_count: int = 0
    ) -> None:
        b_prog = self.query_one("#batch-progress", ProgressBar)
        if total > 0:
            pct = current / total * 100.0
            b_prog.update(progress=pct)
            self.query_one("#batch-percent", Label).update(f"{pct:.0f}%")
            queued_count = max(0, total - current - active_count)
            self.query_one("#batch-label", Label).update(
                f"{current} done - {active_count} active - {queued_count} queued"
            )

    def _on_download_complete(
        self: "OpenAudioApp",
        success: int,
        total: int,
        out_dir: Path,
        skipped: int = 0,
        failed: Optional[int] = None,
        failures: Optional[List[str]] = None,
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
        self.query_one("#batch-label", Label).update(
            f"{success} saved - {skipped} skipped - {failed} failed"
        )

    def _on_download_error(self: "OpenAudioApp", err_msg: str) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        self._set_activity("FAILED")
        title_lbl.update("ERROR")
        info_lbl.update(f"{err_msg}")
        metrics_lbl.update("")

