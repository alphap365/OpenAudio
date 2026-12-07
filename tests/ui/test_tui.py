import asyncio
import threading

from openaudio.core.models import DownloadOptions, DownloadProgress, TrackStatus
from openaudio.ui import tui
from openaudio.ui.tui import (
    ActionDialog,
    DialogAction,
    FilenameConflictScreen,
    OpenAudioApp,
    SeekBar,
)
from textual.widgets import Button, DataTable, Input, Label, ProgressBar


def test_download_status_is_shown_by_dynamic_activity_indicator(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_status():
        app = OpenAudioApp()
        async with app.run_test():
            app._set_activity("DOWNLOADING")

            activity = app.query_one("#activity-indicator", Label)
            metrics = app.query_one("#metrics-label", Label)

            assert activity.render().plain.endswith("STATUS: DOWNLOADING")
            assert metrics.render().plain == ""

    asyncio.run(verify_status())


def test_search_table_does_not_overflow_with_long_results(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_layout():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 24)) as pilot:
            app.action_switch_tab("search")
            app._update_search_table(
                [
                    {
                        "index": 1,
                        "title": "A very long song title that should not expand the table",
                        "artist": "An artist with a longer name",
                        "duration": "04:30",
                        "source": "YTMUSIC",
                    }
                ]
            )
            await pilot.pause()

            table = app.query_one("#search-data-table", DataTable)
            assert table.max_scroll_x == 0

    asyncio.run(verify_layout())


def test_top_tabs_fit_and_stay_centered_at_common_terminal_widths(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_layout():
        for width in (40, 56, 72, 80, 120):
            app = OpenAudioApp()
            async with app.run_test(size=(width, 30)):
                bar = app.query_one(".top-tab-bar")
                buttons = [
                    app.query_one(f"#tab-btn-{name}", Button)
                    for name in ("download", "search", "stream", "settings")
                ]
                regions = [button.region for button in buttons]

                assert bar.region.height == 5
                assert all(region.height == 3 for region in regions)
                assert bar.region.bottom - 1 > max(
                    region.bottom for region in regions
                )
                assert all(region.x >= 0 for region in regions)
                assert all(region.right <= width for region in regions)
                assert all(
                    left.right < right.x
                    for left, right in zip(regions, regions[1:])
                )
                assert regions[0].x + regions[-1].right == width

    asyncio.run(verify_layout())


def test_stream_tab_has_single_track_controls_and_seeking(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_stream_tab():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)):
            app.action_switch_tab("stream")

            assert app.active_tab == "stream"
            assert app.query_one("#pane-stream").display
            assert app.query_one("#stream-track-input", Input)
            assert app.query_one("#btn-stream-play", Button)
            assert app.query_one("#btn-stream-pause", Button).disabled
            assert app.query_one("#stream-seek-bar", SeekBar).disabled
            assert list(app.query("#stream-time-input")) == []

    asyncio.run(verify_stream_tab())


def test_stream_seek_bar_supports_mouse_and_arrow_keys(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_seek_controls():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            calls = []

            class FakeSession:
                vlc = type(
                    "FakeVLC",
                    (),
                    {"State": type("State", (), {"Playing": object()})},
                )
                state = vlc.State.Playing

                def seek_to(self, seconds):
                    calls.append(seconds)

                def close(self):
                    pass

            app.stream_session = FakeSession()
            app._refresh_stream_progress = lambda: None
            app.action_switch_tab("stream")
            seek_bar = app.query_one("#stream-seek-bar", SeekBar)
            seek_bar.disabled = False
            seek_bar.update_playback(20_000, 100_000)
            seek_bar.focus()
            await pilot.press("right")
            await pilot.pause()

            assert calls == [25]
            assert app.query_one("#stream-status", Label).render().plain == "SEEKED TO 00:25"

            calls.clear()
            await pilot.click(
                seek_bar,
                offset=(seek_bar.size.width - 1, 0),
            )
            await pilot.pause()
            assert calls == [100]

    asyncio.run(verify_seek_controls())


def test_search_results_can_be_streamed_directly(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_search_stream():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            track = tui.TrackMetadata(title="Track", artists=["Artist"])
            app.action_switch_tab("search")
            app._update_search_table(
                [
                    {
                        "index": 1,
                        "title": track.title,
                        "artist": track.artist_str,
                        "duration": "03:00",
                        "url": "https://youtube.com/watch?v=abc",
                        "track": track,
                        "source": "YTMUSIC",
                    }
                ]
            )
            app.query_one("#search-data-table", DataTable).move_cursor(row=0)
            started = []
            app.start_stream = lambda track=None: started.append(track)
            await pilot.pause()

            stream_button = app.query_one("#btn-stream-search-selected", Button)
            assert stream_button.region.bottom <= app.size.height
            action_row = app.query_one(".search-actions")
            download_button = app.query_one("#btn-download-search-selected", Button)
            clear_button = app.query_one("#btn-clear-search", Button)
            assert all(button.region.width <= 15 for button in (download_button, stream_button, clear_button))
            group_center = (download_button.region.x + clear_button.region.right) / 2
            row_center = action_row.region.x + action_row.region.width / 2
            assert abs(group_center - row_center) <= 1
            await pilot.click("#btn-stream-search-selected")
            await pilot.pause()

            assert app.active_tab == "stream"
            assert started == [track]
            assert app.query_one("#stream-track-input", Input).value == (
                "Artist - Track"
            )

    asyncio.run(verify_search_stream())


def test_settings_option_rows_fit_inside_card_at_narrow_widths(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_layout():
        for width in (40, 56, 80):
            app = OpenAudioApp()
            async with app.run_test(size=(width, 40)) as pilot:
                app.action_switch_tab("settings")
                await pilot.pause()

                card = app.query_one(".settings-card").region
                buttons = [
                    app.query_one(f"#{button_id}", Button).region
                    for button_id in (
                        "toggle-artwork",
                        "toggle-lyrics",
                        "toggle-save-lrc",
                        "toggle-overwrite",
                    )
                ]
                assert all(
                    region.x >= card.x and region.right <= card.right
                    for region in buttons
                )

    asyncio.run(verify_layout())


def test_track_and_playlist_progress_bars_show_matching_percentages(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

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
            ):
                for selector in (bar_id, percent_id):
                    region = app.query_one(selector).region
                    assert region.x >= row.region.x
                    assert region.right <= row.region.right

    asyncio.run(verify_progress())


def test_partial_download_is_not_reported_as_complete(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_partial_status():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)):
            app._on_download_complete(2, 3, DownloadOptions().output_dir)

            assert app.query_one("#monitor-title", Label).render().plain == "DOWNLOAD PARTIAL"
            assert app.query_one("#track-info-label", Label).render().plain == (
                "Saved: 2 / 3 tracks (1 failed)"
            )
            assert app.query_one("#activity-indicator", Label).render().plain.endswith(
                "STATUS: PARTIAL"
            )

    asyncio.run(verify_partial_status())


def test_filename_conflict_dialog_hides_replace_when_overwrite_is_off(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_actions():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 24)):
            screen = FilenameConflictScreen("Track.mp3", allow_replace=False)
            await app.push_screen(screen)

            assert list(screen.query("#dialog-action-0"))
            assert list(screen.query("#dialog-action-1"))
            assert not list(screen.query("#dialog-action-2"))

            screen.dismiss("skip")
            await app.push_screen(
                FilenameConflictScreen("Track.mp3", allow_replace=True)
            )
            assert list(app.screen.query("#dialog-action-2"))

    asyncio.run(verify_actions())


def test_action_dialog_displays_custom_actions_and_returns_selected_value(
    monkeypatch,
):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_dialog():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 24)) as pilot:
            result = []
            dialog = ActionDialog(
                title="Confirm",
                message="Continue with this operation?",
                actions=[
                    DialogAction("continue", "Continue"),
                    DialogAction("cancel", "Cancel"),
                ],
                cancel_value="cancel",
            )
            await app.push_screen(dialog, result.append)
            await pilot.click("#dialog-action-0")
            await pilot.pause()

            assert result == ["continue"]

    asyncio.run(verify_dialog())


def test_filename_conflict_dialog_returns_choice_to_download_worker(monkeypatch):
    monkeypatch.setattr(tui, "load_config", lambda: {})
    monkeypatch.setattr(tui, "get_download_options", DownloadOptions)

    async def verify_worker_prompt():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 24)) as pilot:
            response = threading.Event()
            result = []
            screen = FilenameConflictScreen("Track.mp3", allow_replace=False)

            def on_resolved(action):
                result.append(action)
                response.set()

            def prompt_from_worker():
                app.push_dialog_from_thread(screen, on_resolved)
                response.wait(timeout=3)

            worker = threading.Thread(target=prompt_from_worker)
            worker.start()
            await pilot.pause()
            await pilot.click("#dialog-action-1")
            await asyncio.to_thread(worker.join, timeout=3)

            assert not worker.is_alive()
            assert result == ["duplicate"]

    asyncio.run(verify_worker_prompt())
