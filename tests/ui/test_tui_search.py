import asyncio
import threading

from openaudio.core.models import DownloadOptions, PlaylistInfo, TrackMetadata
from openaudio.ui import tui
from openaudio.ui.tui import OpenAudioApp
from textual.widgets import (
    Button,
    DataTable,
    Input,
    Label,
)

from tui_test_helpers import _wait_for, _wait_for_worker, _click


def test_search_table_does_not_overflow_with_long_results(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_layout():
        for width in (40, 56, 80):
            app = OpenAudioApp()
            async with app.run_test(size=(width, 24)) as pilot:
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

                pane = app.query_one("#pane-search")
                table = app.query_one("#search-data-table", DataTable)
                action_buttons = [
                    app.query_one(f"#{button_id}", Button)
                    for button_id in (
                        "btn-download-search-selected",
                        "btn-stream-search-selected",
                        "btn-clear-search",
                    )
                ]
                assert table.region.x >= pane.region.x
                assert table.region.right <= pane.region.right
                assert all(
                    button.region.x >= pane.region.x
                    and button.region.right <= pane.region.right
                    and button.region.bottom <= app.size.height
                    for button in action_buttons
                )
                if width >= 56:
                    assert all(
                        left.region.right < right.region.x
                        for left, right in zip(
                            action_buttons, action_buttons[1:]
                        )
                    )
                if width == 80:
                    assert table.max_scroll_x == 0

    asyncio.run(verify_layout())


def test_search_result_requires_an_explicit_action(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_selection_flow():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("search")
            app._update_search_table(
                [
                    {
                        "index": 1,
                        "title": "Track",
                        "artist": "Artist",
                        "duration": "03:00",
                        "url": "https://youtube.com/watch?v=abc",
                        "source": "YTMUSIC",
                    }
                ]
            )
            started = []
            app.start_download_task = lambda query, playlist_info=None: started.append(
                (query, playlist_info)
            )

            table = app.query_one("#search-data-table", DataTable)
            table.focus()
            await pilot.press("enter")
            await pilot.pause()

            assert started == []
            assert app.active_tab == "search"
            assert app.query_one("#search-status", Label).render().plain == (
                "SELECTED - USE AN ACTION BUTTON"
            )

            await _click(pilot, "#btn-download-search-selected")
            await pilot.pause()

            assert len(started) == 1
            assert started[0][0] == "https://youtube.com/watch?v=abc"
            assert app.active_tab == "download"

    asyncio.run(verify_selection_flow())


def test_search_failure_is_not_reported_as_empty_results(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    def fail_search(*args, **kwargs):
        raise RuntimeError("catalog unavailable")

    monkeypatch.setattr(tui.DownloadPipeline, "search_tracks", fail_search)

    async def verify_error_status():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("search")
            app._update_search_table(
                [
                    {
                        "index": 1,
                        "title": "Stale result",
                        "artist": "Artist",
                        "duration": "03:00",
                        "url": "https://youtube.com/watch?v=abc",
                        "source": "YTMUSIC",
                    }
                ]
            )

            worker = app.execute_live_search("new query")
            await _wait_for_worker(pilot, worker)

            assert app.query_one("#search-status", Label).render().plain == (
                "SEARCH FAILED: catalog unavailable"
            )
            assert app.query_one("#search-data-table", DataTable).row_count == 0
            assert app.search_results_cache == []

    asyncio.run(verify_error_status())


def test_search_combines_local_and_online_results(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )
    online_track = TrackMetadata(
        title="Online Song",
        artists=["Online Artist"],
        source_provider="ytmusic",
    )
    monkeypatch.setattr(
        tui.DownloadPipeline,
        "search_tracks",
        lambda *args, **kwargs: PlaylistInfo(
            title="Search Results", tracks=[online_track]
        ),
    )

    async def verify_results_and_actions():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            local_path = tmp_path / "night-drive.mp3"
            local_path.write_bytes(b"audio")
            local_track = TrackMetadata(
                title="Night Drive", artists=["Local Artist"]
            )
            app._get_library().add_track(local_track, local_path)

            app.action_switch_tab("search")
            worker = app.execute_live_search("Night")
            await _wait_for_worker(pilot, worker)

            assert [result["source"] for result in app.search_results_cache] == [
                "LOCAL",
                "YTMUSIC",
            ]
            assert app.query_one("#search-data-table", DataTable).row_count == 2
            assert app.query_one("#search-status", Label).render().plain == (
                "2 RESULTS · 1 LOCAL"
            )

            table = app.query_one("#search-data-table", DataTable)
            table.move_cursor(row=0)
            app.download_selected_search_track()
            assert app.query_one("#search-status", Label).render().plain == (
                "TRACK IS ALREADY IN YOUR LIBRARY"
            )

            played = []
            app.start_local_stream = lambda path, metadata: played.append(
                (path, metadata)
            )
            app.stream_selected_search_track()

            assert app.active_tab == "stream"
            assert played == [(local_path, local_track)]

    asyncio.run(verify_results_and_actions())


def test_search_keeps_local_results_when_catalog_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    def fail_search(*args, **kwargs):
        raise RuntimeError("catalog unavailable")

    monkeypatch.setattr(tui.DownloadPipeline, "search_tracks", fail_search)

    async def verify_local_results_survive():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            local_path = tmp_path / "local.mp3"
            local_path.write_bytes(b"audio")
            app._get_library().add_track(
                TrackMetadata(title="Local Song", artists=["Local Artist"]),
                local_path,
            )

            app.action_switch_tab("search")
            worker = app.execute_live_search("Local")
            await _wait_for_worker(pilot, worker)

            assert len(app.search_results_cache) == 1
            assert app.search_results_cache[0]["source"] == "LOCAL"
            status = app.query_one("#search-status", Label)
            assert status.render().plain == (
                "1 LOCAL RESULTS · CATALOG UNAVAILABLE"
            )
            assert status.tooltip == "catalog unavailable"

    asyncio.run(verify_local_results_survive())


def test_search_results_can_be_streamed_directly(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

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
            await _click(pilot, "#btn-stream-search-selected")
            await pilot.pause()

            assert app.active_tab == "stream"
            assert started == [track]
            assert app.query_one("#stream-track-input", Input).value == (
                "Artist - Track"
            )

    asyncio.run(verify_search_stream())


def test_search_input_debounce_only_runs_latest_query(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)
    calls = []

    def search_tracks(query, **kwargs):
        calls.append(query)
        return PlaylistInfo(title="Search Results", tracks=[])

    monkeypatch.setattr(tui.DownloadPipeline, "search_tracks", search_tracks)

    async def verify_debounce():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("search")
            search_input = app.query_one("#live-search-input", Input)
            for value in ("N", "Ni", "Night"):
                search_input.value = value
                await pilot.pause()

            await _wait_for(
                pilot,
                lambda: calls == ["Night"]
                and app.query_one("#search-status", Label).render().plain
                == "NO RESULTS FOUND",
            )
            assert calls == ["Night"]
            assert app.search_results_cache == []

    asyncio.run(verify_debounce())


def test_newer_search_result_is_not_overwritten_by_slower_search(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)
    old_started = threading.Event()
    release_old = threading.Event()

    def search_tracks(query, **kwargs):
        if query == "old":
            old_started.set()
            if not release_old.wait(timeout=5):
                raise RuntimeError("old search was not released")
            title = "Old Result"
        else:
            title = "New Result"
        track = TrackMetadata(title=title, artists=["Artist"])
        return PlaylistInfo(title="Search Results", tracks=[track])

    monkeypatch.setattr(tui.DownloadPipeline, "search_tracks", search_tracks)

    async def verify_latest_wins():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("search")
            old_worker = app.execute_live_search("old")
            await _wait_for(pilot, old_started.is_set)

            new_worker = app.execute_live_search("new")
            await _wait_for_worker(pilot, new_worker)
            assert [
                result["title"] for result in app.search_results_cache
            ] == ["New Result"]

            release_old.set()
            await _wait_for_worker(pilot, old_worker)
            assert [
                result["title"] for result in app.search_results_cache
            ] == ["New Result"]
            assert app.query_one("#search-status", Label).render().plain == (
                "1 RESULTS"
            )

    asyncio.run(verify_latest_wins())


def test_clear_search_button_resets_results_and_focus(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_clear():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("search")
            search_input = app.query_one("#live-search-input", Input)
            search_input.value = "track"
            app._update_search_table(
                [
                    {
                        "index": 1,
                        "title": "Track",
                        "artist": "Artist",
                        "duration": "03:00",
                        "url": "https://youtube.com/watch?v=abc",
                        "source": "YTMUSIC",
                    }
                ]
            )
            await pilot.pause()

            await _click(pilot, "#btn-clear-search")

            assert search_input.value == ""
            assert app.focused is search_input
            assert app.query_one("#search-data-table", DataTable).row_count == 0
            assert app.search_results_cache == []
            assert app.query_one("#search-status", Label).render().plain == (
                "Search your local library and selected catalog"
            )

    asyncio.run(verify_clear())
