import asyncio

from textual.widgets import Button, Label, ProgressBar
from tui_test_helpers import _click

from openaudio.core.models import (
    DownloadOptions,
    DownloadProgress,
    PlaylistInfo,
    TrackMetadata,
    TrackStatus,
)
from openaudio.ui import tui
from openaudio.ui.tui import OpenAudioApp


def test_download_status_is_shown_by_dynamic_activity_indicator(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_status():
        app = OpenAudioApp()
        async with app.run_test():
            app._set_activity("DOWNLOADING")

            activity = app.query_one("#activity-indicator", Label)
            metrics = app.query_one("#metrics-label", Label)

            assert activity.render().plain.endswith("STATUS: DOWNLOADING")
            assert metrics.render().plain == ""

    asyncio.run(verify_status())


def test_active_download_keeps_queue_controls_visible_and_hides_entry(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_active_layout():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.run_download_worker = lambda *args, **kwargs: None
            app.start_download_task("A track")
            await pilot.pause()

            pane = app.query_one("#pane-download")
            monitor = app.query_one("#download-monitor")
            entry = app.query_one("#download-entry")
            controls = app.query_one("#download-controls")
            assert monitor.display
            assert entry.has_class("hidden")
            assert controls.display
            assert controls.region.bottom <= pane.region.bottom

            app._on_download_error("test cleanup")
            await pilot.pause()
            assert not entry.has_class("hidden")
            assert controls.has_class("hidden")

    asyncio.run(verify_active_layout())


def test_track_and_playlist_progress_bars_show_matching_percentages(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_progress():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)) as pilot:
            monitor = app.query_one("#download-monitor")
            monitor.remove_class("hidden")
            await pilot.pause()

            app._update_progress_ui(
                DownloadProgress(
                    total_tracks=5,
                    status=TrackStatus.DOWNLOADING,
                    download_percent=42.4,
                    speed_str="1.2 MiB/s",
                )
            )
            app._update_batch_progress(2, 5)
            await pilot.pause()

            track_bar = app.query_one("#track-progress", ProgressBar)
            batch_bar = app.query_one("#batch-progress", ProgressBar)
            assert track_bar.progress == 42.4
            assert app.query_one("#track-percent", Label).render().plain == "42%"
            assert batch_bar.progress == 40
            assert app.query_one("#batch-percent", Label).render().plain == "40%"

            rows = list(app.query(".progress-row"))
            for row, bar_id, percent_id in zip(
                rows,
                ("#track-progress", "#batch-progress"),
                ("#track-percent", "#batch-percent"),
                strict=False,
            ):
                for selector in (bar_id, percent_id):
                    region = app.query_one(selector).region
                    assert region.x >= row.region.x
                    assert region.right <= row.region.right

    asyncio.run(verify_progress())


def test_batch_progress_explains_done_active_and_queued_tracks(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_queue_counts():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)):
            app._update_progress_ui(
                DownloadProgress(
                    current_track_idx=3,
                    total_tracks=7,
                    track_title="Current Track",
                    status=TrackStatus.DOWNLOADING,
                    download_percent=42,
                    speed_str="1.2 MiB/s",
                ),
                active_count=3,
                completed=2,
            )

            assert app.query_one("#monitor-title", Label).render().plain == (
                "MULTI-TRACK DOWNLOAD"
            )
            assert app.query_one("#track-info-label", Label).render().plain == (
                "TRACK 3/7 · Current Track"
            )
            assert app.query_one("#batch-label", Label).render().plain == (
                "3 ACTIVE · 2 QUEUED"
            )
            assert app.query_one("#monitor-counter", Label).render().plain == (
                "2 / 7 DONE"
            )

    asyncio.run(verify_queue_counts())


def test_partial_download_is_not_reported_as_complete(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_partial_status():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)):
            app._on_download_complete(2, 3, DownloadOptions().output_dir)

            assert (
                app.query_one("#monitor-title", Label).render().plain
                == "DOWNLOAD PARTIAL"
            )
            assert app.query_one("#track-info-label", Label).render().plain == (
                "Saved: 2 / 3 tracks (0 skipped, 1 failed)"
            )
            assert (
                app.query_one("#activity-indicator", Label)
                .render()
                .plain.endswith("STATUS: PARTIAL")
            )

    asyncio.run(verify_partial_status())


def test_download_completion_reports_skips_and_failure_details(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_outcome_summary():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)):
            app._on_download_complete(
                1,
                3,
                DownloadOptions().output_dir,
                skipped=1,
                failed=1,
                failures=["Track C: source unavailable"],
            )

            assert app.query_one("#track-info-label", Label).render().plain == (
                "Saved: 1 / 3 tracks (1 skipped, 1 failed)"
            )
            metrics = app.query_one("#metrics-label", Label)
            assert metrics.tooltip == "Track C: source unavailable"
            assert app.query_one("#batch-label", Label).render().plain == (
                "1 saved - 1 skipped - 1 failed"
            )

    asyncio.run(verify_outcome_summary())


def test_download_worker_counts_skips_and_failures_separately(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(concurrent_downloads=1),
    )
    progress_updates = []
    update_progress_ui = OpenAudioApp._update_progress_ui

    def record_progress_update(self, progress, *args):
        progress_updates.append(progress.status)
        update_progress_ui(self, progress, *args)

    monkeypatch.setattr(OpenAudioApp, "_update_progress_ui", record_progress_update)

    def process_track(track, _options, **kwargs):
        if track.title == "Skipped":
            kwargs["progress_callback"](
                DownloadProgress(
                    current_track_idx=kwargs["index"],
                    total_tracks=kwargs["total_tracks"],
                    track_title=track.title,
                    status=TrackStatus.SKIPPED,
                )
            )
        elif track.title == "Failed":
            raise RuntimeError("source unavailable")
        else:
            for percent in range(100):
                kwargs["progress_callback"](
                    DownloadProgress(
                        current_track_idx=kwargs["index"],
                        total_tracks=kwargs["total_tracks"],
                        track_title=track.title,
                        status=TrackStatus.DOWNLOADING,
                        download_percent=percent,
                    )
                )
            kwargs["progress_callback"](
                DownloadProgress(
                    current_track_idx=kwargs["index"],
                    total_tracks=kwargs["total_tracks"],
                    track_title=track.title,
                    status=TrackStatus.COMPLETED,
                )
            )

    monkeypatch.setattr(tui.DownloadPipeline, "process_track", process_track)

    async def verify_worker_outcomes():
        app = OpenAudioApp()
        playlist = PlaylistInfo(
            title="Test playlist",
            tracks=[
                TrackMetadata(title="Saved"),
                TrackMetadata(title="Skipped"),
                TrackMetadata(title="Failed"),
            ],
        )
        async with app.run_test(size=(80, 40)):
            app.start_download_task("query", playlist)
            await app.workers.wait_for_complete()

            assert app.query_one("#track-info-label", Label).render().plain == (
                "Saved: 1 / 3 tracks (1 skipped, 1 failed)"
            )
            assert app.query_one("#batch-label", Label).render().plain == (
                "1 saved - 1 skipped - 1 failed"
            )
            assert app.query_one("#metrics-label", Label).tooltip == (
                "Failed: source unavailable"
            )
            assert progress_updates.count(TrackStatus.DOWNLOADING) < 10

    asyncio.run(verify_worker_outcomes())


def test_download_worker_writes_m3u_when_enabled(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(
            output_dir=tmp_path,
            save_m3u=True,
            concurrent_downloads=1,
        ),
    )

    def process_track(track, options, **kwargs):
        folder = options.output_dir / kwargs["folder_name"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{track.title}.mp3"
        path.write_bytes(b"audio")
        kwargs["progress_callback"](
            DownloadProgress(
                current_track_idx=kwargs["index"],
                total_tracks=kwargs["total_tracks"],
                track_title=track.title,
                status=TrackStatus.COMPLETED,
                download_percent=100.0,
            )
        )
        return path

    monkeypatch.setattr(tui.DownloadPipeline, "process_track", process_track)

    async def verify_m3u():
        app = OpenAudioApp()
        playlist = PlaylistInfo(
            title="Test Playlist",
            tracks=[
                TrackMetadata(title="One", artists=["Artist A"]),
                TrackMetadata(title="Two", artists=["Artist B"]),
            ],
        )
        async with app.run_test(size=(80, 40)):
            app.start_download_task("query", playlist)
            await app.workers.wait_for_complete()

            m3u_path = tmp_path / "Test Playlist" / "Test Playlist.m3u8"
            assert m3u_path.exists()
            assert m3u_path.read_text(encoding="utf-8").splitlines() == [
                "#EXTM3U",
                "#EXTINF:0,Artist A - One",
                "One.mp3",
                "#EXTINF:0,Artist B - Two",
                "Two.mp3",
            ]

    asyncio.run(verify_m3u())


def test_download_pause_resume_and_cancel_controls(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_controls():
        app = OpenAudioApp()
        app.run_download_worker = lambda *args, **kwargs: None
        async with app.run_test(size=(80, 30)) as pilot:
            app.start_download_task("A track")
            await pilot.pause()
            pause_button = app.query_one("#btn-pause-download", Button)
            cancel_button = app.query_one("#btn-cancel-download", Button)
            activity = app.query_one("#activity-indicator", Label)
            assert not pause_button.disabled
            assert not cancel_button.disabled
            assert pause_button.label.plain == "PAUSE"

            await _click(pilot, pause_button)
            assert app.download_pause_event.is_set()
            assert pause_button.label.plain == "RESUME"
            assert activity.render().plain.endswith("STATUS: PAUSED")

            await _click(pilot, pause_button)
            assert not app.download_pause_event.is_set()
            assert pause_button.label.plain == "PAUSE"
            assert activity.render().plain.endswith("STATUS: RESUMING")

            await _click(pilot, cancel_button)
            assert app.download_cancel_event.is_set()
            assert pause_button.disabled
            assert cancel_button.disabled
            assert activity.render().plain.endswith("STATUS: CANCELLING")

            app._on_download_error("cleanup")
            await pilot.pause()
            assert app.query_one("#download-entry").display
            assert app.query_one("#download-controls").has_class("hidden")

    asyncio.run(verify_controls())
