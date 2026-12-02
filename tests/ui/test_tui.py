import asyncio
import threading

from openaudio.core.models import DownloadOptions
from openaudio.ui import tui
from openaudio.ui.tui import (
    ActionDialog,
    DialogAction,
    FilenameConflictScreen,
    OpenAudioApp,
)
from textual.widgets import Button, DataTable, Label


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
                    for name in ("download", "search", "settings")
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
