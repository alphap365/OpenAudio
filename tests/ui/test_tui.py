import asyncio
from io import BytesIO
import threading

from PIL import Image as PILImage

from openaudio.core.models import (
    DownloadOptions,
    DownloadProgress,
    PlaylistInfo,
    TrackMetadata,
    TrackStatus,
)
from openaudio.ui import tui
from openaudio.ui.tui import (
    ActionDialog,
    AlbumArt,
    DialogAction,
    FilenameConflictScreen,
    LyricLine,
    OpenAudioApp,
    SeekBar,
)
from openaudio.ui.tui import artwork, stream
from openaudio.ui.tui.queue import QueueEntry
from textual.widgets import Button, DataTable, Input, Label, ProgressBar, Static
from textual.containers import VerticalScroll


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

            await pilot.click("#btn-download-search-selected")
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

            app.execute_live_search("new query")
            await pilot.pause(0.5)

            assert app.query_one("#search-status", Label).render().plain == (
                "SEARCH FAILED: catalog unavailable"
            )
            assert app.query_one("#search-data-table", DataTable).row_count == 0
            assert app.search_results_cache == []

    asyncio.run(verify_error_status())


def test_top_tabs_fit_and_stay_centered_at_common_terminal_widths(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_layout():
        for width in (40, 56, 72, 80, 120):
            app = OpenAudioApp()
            async with app.run_test(size=(width, 30)):
                bar = app.query_one(".top-tab-bar")
                buttons = [
                    app.query_one(f"#tab-btn-{name}", Button)
                    for name in (
                        "download",
                        "search",
                        "stream",
                        "library",
                        "settings",
                    )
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
                assert len(app.query("#mini-player")) == 0

    asyncio.run(verify_layout())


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
            app.execute_live_search("Night")
            await pilot.pause(0.5)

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
            app.execute_live_search("Local")
            await pilot.pause(0.5)

            assert len(app.search_results_cache) == 1
            assert app.search_results_cache[0]["source"] == "LOCAL"
            status = app.query_one("#search-status", Label)
            assert status.render().plain == (
                "1 LOCAL RESULTS · CATALOG UNAVAILABLE"
            )
            assert status.tooltip == "catalog unavailable"

    asyncio.run(verify_local_results_survive())


def test_library_tab_filters_favorites_and_plays_local_tracks(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_library_tab():
        app = OpenAudioApp()
        async with app.run_test(size=(120, 40)) as pilot:
            local_path = tmp_path / "library-song.mp3"
            local_path.write_bytes(b"audio")
            metadata = TrackMetadata(
                title="Library Song",
                artists=["Library Artist"],
            )
            app._get_library().add_track(metadata, local_path)

            app.action_switch_tab("library")
            await pilot.pause()
            table = app.query_one("#library-table", DataTable)
            assert table.row_count == 1
            assert app.query_one("#pane-library").display
            assert app.query_one("#pane-library").max_scroll_y == 0
            assert len(app.query("#mini-player")) == 0

            table.move_cursor(row=0)
            app.toggle_selected_library_favorite()
            assert app._get_library().list_tracks()[0].favorite

            await pilot.click("#lib-tab-playlists")
            await pilot.pause()
            assert app.query_one("#library-playlists-panel").display
            assert app.query_one("#library-songs-panel").has_class("hidden")
            await pilot.click("#btn-library-playlist-create")
            await pilot.pause()
            app.screen.query_one("#playlist-name-input", Input).value = "Road Trip"
            await pilot.click("#dialog-action-0")
            await pilot.pause()
            playlist = app._get_library().list_playlists()[0]
            assert playlist.name == "Road Trip"
            assert playlist.track_count == 0
            await pilot.click("#lib-tab-songs")
            await pilot.pause()
            table.move_cursor(row=0)
            app.add_selected_to_playlist()
            assert app._get_library().list_playlists()[0].track_count == 1
            await pilot.click("#lib-tab-playlists")
            assert app.query_one("#library-playlists-panel").display
            await pilot.click("#lib-tab-songs")
            await pilot.pause()
            assert app.query_one("#library-songs-panel").display

            played = []
            app.start_local_stream = lambda path, track: played.append((path, track))
            await pilot.click("#btn-library-play")
            assert app.active_tab == "stream"
            assert played == [(local_path, metadata)]

    asyncio.run(verify_library_tab())


def test_library_tab_fits_a_compact_terminal(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_compact_layout():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("library")
            await pilot.pause()

            pane = app.query_one("#pane-library")
            table = app.query_one("#library-table", DataTable)
            assert pane.max_scroll_y == 0
            assert table.max_scroll_x == 0
            for widget_id in (
                "library-search-input",
                "lib-tab-songs",
                "lib-tab-playlists",
                "lib-tab-artists",
                "btn-library-scan",
                "btn-library-play",
                "btn-library-queue",
            ):
                widget = app.query_one(f"#{widget_id}")
                assert widget.region.bottom <= pane.region.bottom
            assert app.query_one("#library-playlists-panel").has_class("hidden")

            await pilot.click("#lib-tab-playlists")
            await pilot.pause()
            assert pane.max_scroll_y == 0
            assert app.query_one("#library-songs-panel").has_class("hidden")
            for widget_id in (
                "library-playlist-search",
                "btn-library-playlist-create",
                "library-playlists-table",
                "btn-playlist-play",
                "btn-playlist-queue",
                "btn-playlist-rename",
                "btn-playlist-delete",
            ):
                assert app.query_one(f"#{widget_id}").region.bottom <= pane.region.bottom

            await pilot.click("#lib-tab-artists")
            await pilot.pause()
            assert pane.max_scroll_y == 0
            for widget_id in (
                "library-artists-table",
                "library-artist-tracks-table",
                "btn-artist-play",
                "btn-artist-queue",
            ):
                assert app.query_one(f"#{widget_id}").region.bottom <= pane.region.bottom

    asyncio.run(verify_compact_layout())


def test_library_status_explains_empty_and_filtered_results(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_statuses():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)):
            app.action_switch_tab("library")
            status = app.query_one("#library-status", Label)
            assert status.render().plain == "NO TRACKS INDEXED · SCAN TO ADD MUSIC"

            track_path = tmp_path / "library-track.mp3"
            track_path.write_bytes(b"audio")
            app._get_library().add_track(
                TrackMetadata(title="Local Track", artists=["Local Artist"]),
                track_path,
            )
            search = app.query_one("#library-search-input", Input)
            search.value = "missing"
            app.refresh_library_table()
            assert status.render().plain == "NO MATCHES · 1 TRACK"

            search.value = "Local"
            app.refresh_library_table()
            assert status.render().plain == "1 MATCH · 1 TRACK"

    asyncio.run(verify_statuses())


def test_library_playlist_search_create_dialog_and_shift_delete(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_playlist_controls():
        app = OpenAudioApp()
        async with app.run_test(size=(100, 36)) as pilot:
            app.action_switch_tab("library")
            await pilot.pause()

            pane = app.query_one("#pane-library")
            songs_tab = app.query_one("#lib-tab-songs", Button)
            artists_tab = app.query_one("#lib-tab-artists", Button)
            tab_center = (songs_tab.region.x + artists_tab.region.right) / 2
            pane_center = pane.region.x + pane.region.width / 2
            assert abs(tab_center - pane_center) <= 1

            await pilot.click("#lib-tab-playlists")
            await pilot.pause()

            await pilot.click("#btn-library-playlist-create")
            await pilot.pause()
            assert len(app.screen_stack) == 2
            assert (
                app.screen.query_one(".dialog-title", Static).render().plain
                == "Name of the Playlist"
            )
            assert (
                app.screen.query_one("#dialog-action-1", Button).label.plain
                == "CANCEL"
            )
            assert (
                app.screen.query_one("#dialog-action-0", Button).label.plain
                == "CREATE"
            )
            await pilot.click("#dialog-action-1")
            await pilot.pause()
            assert len(app.screen_stack) == 1
            assert app._get_library().list_playlists() == []

            for name in ("Road Trip", "Focus Mix"):
                await pilot.click("#btn-library-playlist-create")
                await pilot.pause()
                app.screen.query_one("#playlist-name-input", Input).value = name
                await pilot.click("#dialog-action-0")
                await pilot.pause()

            assert [p.name for p in app._get_library().list_playlists()] == [
                "Focus Mix",
                "Road Trip",
            ]
            table = app.query_one("#library-playlists-table", DataTable)
            assert table.row_count == 3

            search = app.query_one("#library-playlist-search", Input)
            search.value = "road"
            await pilot.pause()
            assert table.row_count == 1
            assert table.get_row_at(0)[1] == "Road Trip"

            search.value = ""
            await pilot.pause()
            assert table.row_count == 3

            table.focus()
            table.move_cursor(row=2)
            await pilot.pause()
            await pilot.press("shift+delete")
            await pilot.pause()
            assert [p.name for p in app._get_library().list_playlists()] == [
                "Focus Mix"
            ]
            assert table.row_count == 2
            assert "DELETED PLAYLIST: ROAD TRIP" in app.query_one(
                "#library-status", Label
            ).render().plain

            table.move_cursor(row=0)
            await pilot.pause()
            await pilot.press("shift+delete")
            await pilot.pause()
            assert len(app._get_library().list_playlists()) == 1
            assert "CANNOT BE DELETED" in app.query_one(
                "#library-status", Label
            ).render().plain

    asyncio.run(verify_playlist_controls())


def test_stream_file_url_input_plays_local_audio_and_queues_it(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_local_file_url():
        app = OpenAudioApp()
        async with app.run_test(size=(100, 36)) as pilot:
            path = tmp_path / "local song.mp3"
            path.write_bytes(b"audio")
            metadata = TrackMetadata(
                title="Local Song",
                artists=["Local Artist"],
            )
            app._get_library().add_track(metadata, path)
            app.action_switch_tab("stream")
            await pilot.pause()

            played = []
            app.start_local_stream = lambda local_path, track: played.append(
                (local_path, track)
            )
            input_widget = app.query_one("#stream-track-input", Input)
            input_widget.value = path.as_uri()
            input_widget.focus()
            await pilot.press("enter")
            await pilot.pause()

            assert played == [(path, metadata)]
            assert len(app.playback_queue.entries) == 1
            entry = app.playback_queue.entries[0]
            assert entry.path == path
            assert entry.track == metadata
            assert app.playback_queue.index == 0
            assert app.playback_queue.source_label == "Local file"
            assert app.query_one(
                "#stream-queue-source", Label
            ).render().plain == "PLAYING FROM: Local file"

    asyncio.run(verify_local_file_url())


def test_stream_tab_has_single_track_controls_and_seeking(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_stream_tab():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)):
            app.action_switch_tab("stream")

            assert app.active_tab == "stream"
            assert app.query_one("#pane-stream").display
            assert app.query_one("#stream-track-input", Input)
            play_pause = app.query_one("#btn-stream-play-pause", Button)
            assert play_pause.label.plain == "PLAY"
            assert play_pause.disabled is False
            assert list(app.query("#btn-stream-play")) == []
            assert list(app.query("#btn-stream-pause")) == []
            stop = app.query_one("#btn-stream-stop", Button)
            assert stop.disabled is True
            assert stop.has_class("hidden")
            assert app.query_one("#stream-seek-bar", SeekBar).disabled
            assert list(app.query("#stream-time-input")) == []

    asyncio.run(verify_stream_tab())


def test_stream_lyrics_preview_and_full_view_follow_the_current_line(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_lyrics():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)) as pilot:
            app.action_switch_tab("stream")
            lines = [
                (0.0, "First line"),
                (5.0, "Second line"),
                (10.0, "Third line"),
            ]
            app._on_stream_lyrics_ready(lines, None, app._stream_generation)
            await pilot.pause()
            await pilot.pause()

            preview = app.query_one("#stream-lyrics-preview", Label)
            toggle = app.query_one("#btn-stream-lyrics-toggle", Button)
            full = app.query_one("#stream-lyrics-full", VerticalScroll)

            assert not preview.has_class("hidden")
            assert not toggle.has_class("hidden")
            assert full.has_class("hidden")

            app._refresh_stream_lyrics(6.0)
            rendered = preview.render()
            assert rendered.plain == "First line\nSecond line\nThird line"
            bold_text = "".join(
                rendered.plain[span.start:span.end]
                for span in rendered.spans
                if "bold" in str(span.style)
            )
            assert "Second line" in bold_text
            assert "First line" not in bold_text

            assert app._stream_lyric_widgets[1].has_class("lyric-line-active")

            await pilot.click(toggle)
            await pilot.pause(0.2)
            assert not full.has_class("hidden")
            assert toggle.label.plain == "HIDE FULL LYRICS"

            # Expanding scrolls the card, so let that layout settle before
            # clicking the button again.
            await pilot.click(toggle)
            await pilot.pause(0.2)
            assert full.has_class("hidden")
            assert toggle.label.plain == "SHOW FULL LYRICS"

    asyncio.run(verify_lyrics())


def test_expanded_lyrics_keep_the_stream_card_frame_inside_the_pane(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_frame():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 24)) as pilot:
            app.action_switch_tab("stream")
            lines = [(index * 5.0, f"Lyric line {index}") for index in range(1, 30)]
            app._on_stream_lyrics_ready(lines, None, app._stream_generation)
            await pilot.pause()
            await pilot.pause()

            app._set_stream_lyrics_expanded(True)
            await pilot.pause()
            await pilot.pause()

            pane = app.query_one("#pane-stream")
            card = app.query_one(".stream-card")

            # The bordered card scrolls its own content, so the frame must stay
            # fully inside the pane instead of being cut off by pane scrolling.
            assert card.region.y >= pane.region.y
            assert card.region.bottom <= pane.region.bottom
            assert card.region.x >= pane.region.x
            assert card.region.right <= pane.region.right
            assert card.max_scroll_y > 0

    asyncio.run(verify_frame())


def test_romanize_setting_transliterates_stream_lyrics(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_romanize():
        app = OpenAudioApp()
        async with app.run_test(size=(100, 60)) as pilot:
            assert app.romanize_lyrics is True

            app.action_switch_tab("stream")
            lines = [
                (0.0, "ਜਿੱਤਾਂ ਦੇ ਸ਼ੌਂਕੀ"),
                (5.0, "ਮੈਂ ਕਿਹਾ ਦੱਸ ਕੇ"),
            ]
            app._on_stream_lyrics_ready(lines, None, app._stream_generation)
            await pilot.pause()
            await pilot.pause()

            widgets = app._stream_lyric_widgets
            assert widgets[0].render().plain == "jittan de shaunki"

            app.action_switch_tab("settings")
            await pilot.pause()
            # The settings card scrolls on short terminals; bring the
            # romanize toggle fully into view before clicking it.
            card = app.query_one(".settings-card", VerticalScroll)
            card.scroll_to_widget(
                app.query_one("#toggle-romanize", Button), animate=False
            )
            await pilot.pause()
            await pilot.click("#toggle-romanize")
            await pilot.pause(0.6)

            assert app.romanize_lyrics is False
            assert widgets[0].render().plain == "ਜਿੱਤਾਂ ਦੇ ਸ਼ੌਂਕੀ"

            await pilot.click("#toggle-romanize")
            await pilot.pause(0.6)
            assert widgets[0].render().plain == "jittan de shaunki"

    asyncio.run(verify_romanize())


def test_stream_lyrics_without_synced_content_shows_message(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_fallback():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)) as pilot:
            app.action_switch_tab("stream")
            app._on_stream_lyrics_ready([], "plain text only", app._stream_generation)
            await pilot.pause()

            preview = app.query_one("#stream-lyrics-preview", Label)
            toggle = app.query_one("#btn-stream-lyrics-toggle", Button)

            assert not preview.has_class("hidden")
            assert preview.render().plain == "LYRICS AVAILABLE BUT NOT TIME-SYNCED"
            assert toggle.has_class("hidden")

    asyncio.run(verify_fallback())


def test_stream_seek_bar_supports_mouse_and_arrow_keys(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_seek_controls():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            calls = []

            class FakeSession:
                vlc = type(
                    "FakeVLC",
                    (),
                    {
                        "State": type(
                            "State",
                            (),
                            {
                                "Playing": object(),
                                "Ended": object(),
                                "Error": object(),
                            },
                        )
                    },
                )
                state = vlc.State.Playing

                def seek_to(self, seconds):
                    calls.append(seconds)

                def close(self):
                    pass

            app.stream_session = FakeSession()
            app._refresh_stream_progress = lambda: None
            app.action_switch_tab("stream")
            await pilot.pause()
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


def test_stream_ready_shows_centered_artwork_and_metadata(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_ready_state():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 50)) as pilot:
            app.action_switch_tab("stream")
            await pilot.pause()

            # Metadata labels stay hidden until a track is actually playing.
            for selector in (
                "#stream-track-label",
                "#stream-artist-label",
                "#stream-album-label",
                "#stream-art",
            ):
                assert app.query_one(selector).has_class("hidden")

            class FakeSession:
                vlc = type(
                    "FakeVLC",
                    (),
                    {
                        "State": type(
                            "State",
                            (),
                            {
                                "Playing": object(),
                                "Ended": object(),
                                "Error": object(),
                            },
                        )
                    },
                )
                state = vlc.State.Playing
                current_time_ms = 0
                duration_ms = 100_000

                def close(self):
                    pass

            # Avoid the lyrics worker hitting the network in this test.
            app.fetch_lyrics = False
            track = TrackMetadata(
                title="Song Title",
                artists=["The Artist"],
                album="The Album",
                release_year="2024",
                source_provider="spotify",
                cover_url=None,
            )
            app._on_stream_ready(FakeSession(), track, app._stream_generation)

            art = app.query_one("#stream-art", AlbumArt)
            for _ in range(30):
                await pilot.pause(0.1)
                if not art.has_class("hidden"):
                    break
            assert not art.has_class("hidden")

            assert app.query_one("#stream-header", Label).render().plain == (
                "NOW PLAYING"
            )
            assert app.query_one("#stream-track-label", Label).render().plain == (
                "Song Title"
            )
            assert app.query_one("#stream-artist-label", Label).render().plain == (
                "The Artist"
            )
            assert app.query_one("#stream-album-label", Label).render().plain == (
                "The Album · 2024 · SPOTIFY"
            )

            # No cover URL: the placeholder image is shown, sized to the
            # responsive artwork cell block for this terminal width.
            assert isinstance(art.image, PILImage.Image)
            assert art.image.size == (300, 300)
            assert art.region.width == 24
            assert art.region.height == 12

            # The artwork is horizontally centered in the screen.
            center_x = (art.region.x + art.region.right) // 2
            assert abs(center_x - 40) <= 2

    asyncio.run(verify_ready_state())


def test_local_stream_uses_embedded_cover_at_high_resolution(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)
    cover_buffer = BytesIO()
    PILImage.new("RGB", (1200, 600), color="white").save(cover_buffer, format="PNG")
    cover_bytes = cover_buffer.getvalue()

    class FakePicture:
        type = 3
        data = cover_bytes

    class FakeTags:
        def getall(self, key):
            return [FakePicture()] if key == "APIC" else []

        def get(self, key, default=None):
            return default

    class FakeAudio:
        tags = FakeTags()
        pictures = []

    monkeypatch.setattr(artwork, "MutagenFile", lambda path: FakeAudio())

    def fail_fetch(url):
        raise AssertionError("unexpected URL fetch")

    monkeypatch.setattr(stream, "fetch_cover_bytes", fail_fetch)

    async def verify_local_cover():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 50)) as pilot:
            app.action_switch_tab("stream")

            class FakeSession:
                vlc = type(
                    "FakeVLC",
                    (),
                    {
                        "State": type(
                            "State",
                            (),
                            {
                                "Playing": object(),
                                "Ended": object(),
                                "Error": object(),
                            },
                        )
                    },
                )
                state = vlc.State.Playing
                current_time_ms = 0
                duration_ms = 100_000

                def close(self):
                    pass

            app.fetch_lyrics = False
            track = TrackMetadata(
                title="Local Song",
                artists=["Local Artist"],
                cover_url="https://example.test/cover.jpg",
                source_provider="local",
            )
            path = tmp_path / "local-song.mp3"
            app._on_stream_ready(FakeSession(), track, app._stream_generation, path)

            art = app.query_one("#stream-art", AlbumArt)
            for _ in range(30):
                await pilot.pause(0.1)
                if not art.has_class("hidden"):
                    break

            assert not art.has_class("hidden")
            assert isinstance(art.image, PILImage.Image)
            assert art.image.size == (600, 300)

    asyncio.run(verify_local_cover())


def test_clicking_a_lyric_line_seeks_to_its_timestamp(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_lyric_seek():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)) as pilot:
            app.action_switch_tab("stream")
            await pilot.pause()

            calls = []

            class FakeSession:
                vlc = type(
                    "FakeVLC",
                    (),
                    {"State": type("State", (), {"Playing": object()})},
                )
                state = vlc.State.Playing
                current_time_ms = 0
                duration_ms = 100_000

                def seek_to(self, seconds):
                    calls.append(seconds)

                def close(self):
                    pass

            app.stream_session = FakeSession()
            app._refresh_stream_progress = lambda: None
            lines = [
                (0.0, "First line"),
                (5.0, "Second line"),
                (10.0, "Third line"),
            ]
            app._on_stream_lyrics_ready(lines, None, app._stream_generation)
            await pilot.pause()
            await pilot.pause()

            target = app._stream_lyric_widgets[1]
            assert isinstance(target, LyricLine)
            assert target.seconds == 5.0

            app._set_stream_lyrics_expanded(True)
            await pilot.pause()
            await pilot.pause()

            await pilot.click(target)
            await pilot.pause()

            assert calls == [5.0]
            assert app.query_one("#stream-status", Label).render().plain == (
                "SEEKED TO 00:05"
            )

    asyncio.run(verify_lyric_seek())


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
            await pilot.click("#btn-stream-search-selected")
            await pilot.pause()

            assert app.active_tab == "stream"
            assert started == [track]
            assert app.query_one("#stream-track-input", Input).value == (
                "Artist - Track"
            )

    asyncio.run(verify_search_stream())


def test_settings_option_rows_fit_inside_card_at_narrow_widths(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_layout():
        for width in (40, 56, 80):
            app = OpenAudioApp()
            async with app.run_test(size=(width, 40)) as pilot:
                app.action_switch_tab("settings")
                await pilot.pause()

                card = app.query_one(".settings-card").region
                output_directory = app.query_one("#setting-output-dir", Input).region
                buttons = [
                    app.query_one(f"#{button_id}", Button).region
                    for button_id in (
                        "fmt-mp3",
                        "fmt-flac",
                        "fmt-opus",
                        "fmt-wav",
                        "fmt-m4a",
                        "br-320k",
                        "br-256k",
                        "br-192k",
                        "br-128k",
                        "concurrent-1",
                        "concurrent-2",
                        "concurrent-3",
                        "concurrent-4",
                        "concurrent-5",
                        "source-auto",
                        "source-spotify",
                        "source-ytmusic",
                        "toggle-fill-tags",
                        "toggle-artwork",
                        "toggle-lyrics",
                        "toggle-romanize",
                        "toggle-save-lrc",
                        "toggle-overwrite",
                    )
                ]
                assert (
                    output_directory.x >= card.x
                    and output_directory.right <= card.right
                )
                assert all(
                    region.x >= card.x and region.right <= card.right
                    for region in buttons
                )
                if width >= 56:
                    spaced_rows = (
                        ("fmt-mp3", "fmt-flac", "fmt-opus", "fmt-wav", "fmt-m4a"),
                        ("br-320k", "br-256k", "br-192k", "br-128k"),
                        tuple(f"concurrent-{n}" for n in range(1, 6)),
                        ("source-auto", "source-spotify", "source-ytmusic"),
                        ("toggle-artwork", "toggle-lyrics"),
                        ("toggle-save-lrc", "toggle-overwrite"),
                    )
                    for row in spaced_rows:
                        regions = [
                            app.query_one(f"#{button_id}", Button).region
                            for button_id in row
                        ]
                        assert all(
                            left.right < right.x
                            for left, right in zip(regions, regions[1:])
                        )

    asyncio.run(verify_layout())


def test_settings_edits_apply_only_after_a_successful_save(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    options = iter(
        (DownloadOptions(format="mp3"), DownloadOptions(format="flac"))
    )
    next_options = lambda: next(options)  # noqa: E731
    monkeypatch.setattr(tui.app, "get_download_options", next_options)
    monkeypatch.setattr(tui.settings, "get_download_options", next_options)
    monkeypatch.setattr(tui.settings, "save_config", lambda config: tui.CONFIG_FILE)

    async def verify_save_flow():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 100)) as pilot:
            app.action_switch_tab("settings")
            await pilot.pause()
            assert app.query_one("#settings-status-label", Label).render().plain == ""

            await pilot.click("#source-spotify")
            await pilot.pause()
            await pilot.click("#fmt-flac")
            await pilot.pause()

            assert app.search_source == "spotify"
            assert app.selected_format == "flac"
            assert app.active_search_source == "auto"
            assert app.download_options.format == "mp3"
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "UNSAVED CHANGES"
            )

            await pilot.click("#btn-save-settings")

            assert app.active_search_source == "spotify"
            assert app.config["search_source"] == "spotify"
            assert app.config["format"] == "flac"
            assert app.download_options.format == "flac"
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "✓ SETTINGS SAVED"
            )

    asyncio.run(verify_save_flow())


def test_failed_settings_save_does_not_apply_draft_values(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)
    monkeypatch.setattr(tui.settings, "save_config", lambda config: None)

    async def verify_failed_save():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 100)) as pilot:
            app.action_switch_tab("settings")
            await pilot.pause()
            await pilot.click("#source-spotify")
            await pilot.pause()
            await pilot.click("#btn-save-settings")

            assert app.search_source == "spotify"
            assert app.active_search_source == "auto"
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "NOT APPLIED: SAVE FAILED"
            )
            assert (
                app.query_one("#settings-status-label", Label).tooltip
                == "Could not write the config or fallback file."
            )

    asyncio.run(verify_failed_save())


def test_settings_about_section_shows_copyright_and_opens_links(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)
    opened = []

    def fake_open(url):
        opened.append(url)
        return True

    monkeypatch.setattr(tui.settings.webbrowser, "open", fake_open)

    async def verify_about():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 100)) as pilot:
            app.action_switch_tab("settings")
            await pilot.pause()

            assert app.query_one(".about-copyright", Label).render().plain == (
                "© 2026 OpenAudio · MIT License"
            )
            assert app.query_one(".about-version", Label).render().plain.startswith(
                "OpenAudio v"
            )

            await pilot.click("#btn-about-issues")
            await pilot.pause()
            assert opened == ["https://github.com/alphap365/OpenAudio/issues/new"]
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "OPENED IN BROWSER"
            )

            await pilot.click("#btn-about-github")
            await pilot.pause()
            assert opened[-1] == "https://github.com/alphap365/OpenAudio"

            await pilot.click("#btn-about-releases")
            await pilot.pause()
            assert opened[-1] == "https://github.com/alphap365/OpenAudio/releases"

    asyncio.run(verify_about())


def test_settings_card_scrolls_on_short_terminals(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_settings_frame():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)) as pilot:
            app.action_switch_tab("settings")
            await pilot.pause()
            await pilot.pause()

            pane = app.query_one("#pane-settings")
            card = app.query_one(".settings-card")

            # The bordered card must stay inside the pane and scroll its own
            # content, keeping SAVE and the About section reachable.
            assert card.region.y >= pane.region.y
            assert card.region.bottom <= pane.region.bottom
            assert card.max_scroll_y > 0

            issues_button = app.query_one("#btn-about-issues", Button)
            card.scroll_to_widget(issues_button, animate=False)
            await pilot.pause()
            await pilot.pause()
            assert issues_button.region.bottom <= app.screen.size.height

    asyncio.run(verify_settings_frame())


def test_lrc_option_requires_lyrics_to_be_enabled(monkeypatch):
    monkeypatch.setattr(
        tui.app, "load_config", lambda: {"fetch_lyrics": False, "save_lrc": True}
    )
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_dependency():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 100)) as pilot:
            app.action_switch_tab("settings")
            await pilot.pause()
            lrc_button = app.query_one("#toggle-save-lrc", Button)
            assert lrc_button.disabled
            assert lrc_button.label.plain == "SAVE LRC: ON"
            assert app.query_one("#toggle-fill-tags", Button).label.plain == (
                "FILL MISSING METADATA: ON"
            )

            await pilot.click("#toggle-lyrics")
            await pilot.pause()

            assert not app.query_one("#toggle-save-lrc", Button).disabled

    asyncio.run(verify_dependency())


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

            assert app.query_one("#monitor-title", Label).render().plain == "DOWNLOAD PARTIAL"
            assert app.query_one("#track-info-label", Label).render().plain == (
                "Saved: 2 / 3 tracks (0 skipped, 1 failed)"
            )
            assert app.query_one("#activity-indicator", Label).render().plain.endswith(
                "STATUS: PARTIAL"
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


def test_settings_save_m3u_toggle_persists(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)
    monkeypatch.setattr(tui.settings, "get_download_options", DownloadOptions)
    saved = []

    def fake_save(config):
        saved.append(config)
        return tui.CONFIG_FILE

    monkeypatch.setattr(tui.settings, "save_config", fake_save)

    async def verify_toggle():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 100)) as pilot:
            app.action_switch_tab("settings")
            await pilot.pause()
            await pilot.click("#toggle-save-m3u")
            await pilot.pause()

            assert app.save_m3u is True
            assert app.query_one("#toggle-save-m3u", Button).label.plain == (
                "SAVE M3U: ON"
            )
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "UNSAVED CHANGES"
            )

            await pilot.click("#btn-save-settings")
            assert saved and saved[-1]["save_m3u"] is True

    asyncio.run(verify_toggle())


def test_filename_conflict_dialog_hides_replace_when_overwrite_is_off(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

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
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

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
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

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


class _FakeQueueSession:
    vlc = type(
        "FakeQueueVLC",
        (),
        {
            "State": type(
                "State",
                (),
                {
                    "Playing": object(),
                    "Ended": object(),
                    "Error": object(),
                    "Paused": object(),
                },
            )
        },
    )

    def __init__(self):
        self.state = self.vlc.State.Playing
        self.current_time_ms = 0
        self.duration_ms = 100_000
        self.closed = False

    def pause(self):
        self.state = self.vlc.State.Paused

    def resume(self):
        self.state = self.vlc.State.Playing

    def close(self):
        self.closed = True


def test_stream_play_pause_and_stop_buttons_toggle_state(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_toggle():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("stream")
            await pilot.pause()
            worker_calls = []
            app.run_stream_worker = (
                lambda query, generation, track=None, preserve_queue=False: worker_calls.append(
                    (query, track, preserve_queue)
                )
            )
            app.load_stream_artwork = lambda *args, **kwargs: None
            app.load_stream_lyrics = lambda *args, **kwargs: None

            button = app.query_one("#btn-stream-play-pause", Button)
            stop_button = app.query_one("#btn-stream-stop", Button)
            assert stop_button.has_class("hidden")
            assert stop_button.disabled is True

            input_widget = app.query_one("#stream-track-input", Input)
            input_widget.value = "query"
            await pilot.click(button)
            await pilot.pause()
            assert worker_calls[-1] == ("query", None, False)
            assert button.label.plain == "PLAY"
            assert button.disabled is True
            assert stop_button.label.plain == "CANCEL"
            assert not stop_button.has_class("hidden")
            assert stop_button.disabled is False

            await pilot.click(stop_button)
            await pilot.pause()
            assert stop_button.has_class("hidden")
            assert stop_button.disabled is True
            assert button.label.plain == "PLAY"
            assert button.disabled is False
            assert app.query_one("#stream-status", Label).render().plain == (
                "CANCELLED"
            )

            session = _FakeQueueSession()
            track = TrackMetadata(title="One", artists=["Artist"])
            app._on_stream_ready(session, track, app._stream_generation)
            await pilot.pause()
            assert button.label.plain == "PAUSE"
            assert button.disabled is False
            assert stop_button.label.plain == "STOP"
            assert not stop_button.has_class("hidden")
            assert stop_button.disabled is False
            assert not app.query_one("#stream-track-label", Label).has_class("hidden")
            assert not app.query_one("#stream-artist-label", Label).has_class("hidden")
            app.query_one("#stream-art", AlbumArt).remove_class("hidden")

            await pilot.click(button)
            await pilot.pause()
            assert session.state == session.vlc.State.Paused
            assert button.label.plain == "RESUME"
            assert stop_button.label.plain == "STOP"
            assert not stop_button.has_class("hidden")
            assert app.query_one("#stream-status", Label).render().plain == "PAUSED"

            await pilot.click(button)
            await pilot.pause()
            assert session.state == session.vlc.State.Playing
            assert button.label.plain == "PAUSE"
            assert app.query_one("#stream-status", Label).render().plain == "PLAYING"

            await pilot.click(stop_button)
            await pilot.pause()
            assert session.closed
            assert button.label.plain == "PLAY"
            assert button.disabled is False
            assert stop_button.has_class("hidden")
            assert stop_button.disabled is True
            assert app.query_one("#stream-status", Label).render().plain == "STOPPED"
            assert app.query_one("#stream-header", Label).render().plain == "STREAM"
            for label_id in (
                "#stream-track-label",
                "#stream-artist-label",
                "#stream-album-label",
            ):
                assert app.query_one(label_id, Label).has_class("hidden")
            assert app.query_one("#stream-art", AlbumArt).has_class("hidden")
            assert app.query_one("#stream-time-label", Label).render().plain == (
                "00:00 / 00:00"
            )
            seek_bar = app.query_one("#stream-seek-bar", SeekBar)
            assert seek_bar.disabled is True
            assert seek_bar.current_seconds == 0
            assert seek_bar.duration_seconds == 0

    asyncio.run(verify_toggle())


def test_stream_queue_layout_is_responsive(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_layout():
        wide = OpenAudioApp()
        async with wide.run_test(size=(120, 40)) as pilot:
            wide.action_switch_tab("stream")
            await pilot.pause()

            pane = wide.query_one("#pane-stream")
            card = wide.query_one(".stream-card")
            panel = wide.query_one("#stream-queue-panel")
            assert not panel.has_class("hidden")
            assert card.region.right <= panel.region.x
            assert card.region.x >= pane.region.x
            assert panel.region.right <= pane.region.right
            assert wide.query_one("#btn-stream-prev", Button).label.plain == "«"
            assert wide.query_one("#btn-stream-next", Button).label.plain == "»"
            assert wide.query_one("#stream-queue-table", DataTable)
            assert wide.query_one("#btn-stream-shuffle", Button)
            assert wide.query_one("#btn-stream-repeat", Button)

        narrow = OpenAudioApp()
        async with narrow.run_test(size=(80, 24)) as pilot:
            narrow.action_switch_tab("stream")
            await pilot.pause()
            pane = narrow.query_one("#pane-stream")
            card = narrow.query_one(".stream-card")
            panel = narrow.query_one("#stream-queue-panel")
            assert panel.has_class("hidden")
            assert card.display
            assert pane.max_scroll_y == 0

            await pilot.click("#btn-stream-queue-toggle")
            await pilot.pause()
            assert not panel.has_class("hidden")
            assert not card.display
            assert panel.region.x >= pane.region.x
            assert panel.region.right <= pane.region.right
            assert panel.region.bottom <= pane.region.bottom
            assert panel.max_scroll_y > 0

            await pilot.click("#btn-stream-queue-close")
            await pilot.pause()
            assert panel.has_class("hidden")
            assert card.display

    asyncio.run(verify_layout())


def test_stream_queue_controls_shortcuts_and_removal(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_controls():
        app = OpenAudioApp()
        async with app.run_test(size=(120, 40)) as pilot:
            tracks = [
                TrackMetadata(title=title, artists=["Artist"])
                for title in ("One", "Two", "Three")
            ]
            entries = [QueueEntry(track=track) for track in tracks]
            started = []
            app.start_stream = lambda track=None: started.append(track)

            app.action_switch_tab("stream")
            app.play_entries(entries, 0, "Test Queue")
            await pilot.pause()

            table = app.query_one("#stream-queue-table", DataTable)
            assert started == [tracks[0]]
            assert table.row_count == 3
            assert app.query_one("#stream-queue-source", Label).render().plain == (
                "PLAYING FROM: Test Queue"
            )
            assert not app.query_one("#btn-stream-next", Button).disabled
            assert not app.query_one("#btn-stream-prev", Button).disabled

            app.next_track()
            assert started[-1] == tracks[1]
            assert app.playback_queue.index == 1
            app.previous_track()
            assert started[-1] == tracks[0]
            assert app.playback_queue.index == 0

            app.next_track()
            app.next_track()
            assert started[-1] == tracks[2]
            app.cycle_queue_repeat()
            assert app.query_one("#btn-stream-repeat", Button).label.plain == (
                "REPEAT: ALL"
            )
            app.next_track()
            assert started[-1] == tracks[0]

            input_widget = app.query_one("#stream-track-input", Input)
            input_widget.focus()
            await pilot.press("shift+right")
            assert started[-1] == tracks[1]
            await pilot.press("shift+left")
            assert started[-1] == tracks[0]

            await pilot.click("#btn-stream-shuffle")
            await pilot.pause()
            assert app.playback_queue.shuffle
            assert app.query_one("#btn-stream-shuffle", Button).label.plain == (
                "SHUFFLE: ON"
            )
            await pilot.click("#btn-stream-shuffle")
            await pilot.pause()
            assert not app.playback_queue.shuffle

            app._play_queue_row(2)
            assert started[-1] == tracks[2]
            table.move_cursor(row=0)
            app.remove_selected_queue_entry()
            assert len(app.playback_queue.entries) == 2
            assert app.playback_queue.current.track == tracks[2]
            assert app.query_one("#stream-status", Label).render().plain == (
                "REMOVED FROM QUEUE"
            )

            app.clear_queue()
            assert len(app.playback_queue.entries) == 0
            assert table.has_class("hidden")
            assert not app.query_one("#stream-queue-empty", Label).has_class("hidden")
            assert app.query_one("#stream-queue-source", Label).render().plain == (
                "PLAYING FROM: —"
            )
            assert app.query_one("#btn-stream-next", Button).disabled
            assert app.query_one("#btn-stream-prev", Button).disabled

    asyncio.run(verify_controls())


def test_stream_auto_advances_and_skips_failed_queue_entries(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_auto_advance():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            tracks = [
                TrackMetadata(title=title, artists=["Artist"])
                for title in ("One", "Two", "Three")
            ]
            entries = [QueueEntry(track=track) for track in tracks]
            started = []
            app.start_stream = lambda track=None: started.append(track)

            app.play_entries(entries, 0, "Auto")
            assert started == [tracks[0]]
            session = _FakeQueueSession()
            app._on_stream_ready(session, tracks[0], app._stream_generation)
            await pilot.pause()

            session.state = session.vlc.State.Ended
            app._refresh_stream_progress()
            assert session.closed
            assert app.playback_queue.index == 1
            assert started == [tracks[0], tracks[1]]

            app._on_stream_error("boom", app._stream_generation)
            assert app.playback_queue.index == 2
            assert started == [tracks[0], tracks[1], tracks[2]]

            app._on_stream_error("fatal", app._stream_generation)
            assert app.playback_queue.index == 2
            assert app.query_one("#stream-status", Label).render().plain == (
                "ERROR: fatal"
            )
            play_pause = app.query_one("#btn-stream-play-pause", Button)
            assert play_pause.disabled is False
            assert play_pause.label.plain == "PLAY"
            stop_button = app.query_one("#btn-stream-stop", Button)
            assert stop_button.disabled is True
            assert stop_button.has_class("hidden")

    asyncio.run(verify_auto_advance())


def test_stream_direct_input_and_queue_entries_preserve_queue(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_queueing():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)):
            worker_calls = []
            app.run_stream_worker = (
                lambda query, generation, track=None, preserve_queue=False: worker_calls.append(
                    (query, track, preserve_queue)
                )
            )
            tracks = [
                TrackMetadata(title=title, artists=["Artist"])
                for title in ("One", "Two")
            ]
            app.playback_queue.set_entries(
                [QueueEntry(track=track) for track in tracks], 0, "Old Queue"
            )
            input_widget = app.query_one("#stream-track-input", Input)
            input_widget.value = "new query"
            app.start_stream()

            assert app.playback_queue.entries == []
            assert worker_calls[-1] == ("new query", None, False)

            app.is_stream_loading = False
            query_entry = QueueEntry(track=tracks[1], query="https://example.test/two")
            app.playback_queue.set_entries([query_entry], 0, "Search results")
            app._start_queue_entry(0)

            assert len(app.playback_queue.entries) == 1
            assert app.playback_queue.index == 0
            assert worker_calls[-1] == (
                "https://example.test/two",
                None,
                True,
            )

            app.is_stream_loading = False
            session = _FakeQueueSession()
            app.playback_queue.clear()
            app._on_stream_ready(
                session,
                tracks[0],
                app._stream_generation,
                None,
                tracks,
                "Direct input · Playlist",
            )
            assert [entry.track.title for entry in app.playback_queue.entries] == [
                "One",
                "Two",
            ]
            assert app.playback_queue.source_label == "Direct input · Playlist"

    asyncio.run(verify_queueing())


def test_library_playlists_and_artists_ui(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_library_sections():
        app = OpenAudioApp()
        async with app.run_test(size=(100, 36)) as pilot:
            library = app._get_library()
            paths = {}
            metadata = {}
            for name, artist, album in (
                ("Song One", "Artist A", "Album X"),
                ("Song Two", "Artist A", "Album Y"),
                ("Song Three", "Artist B", "Album X"),
            ):
                path = tmp_path / f"{name.replace(' ', '-').lower()}.mp3"
                path.write_bytes(b"audio")
                paths[name] = path
                metadata[name] = TrackMetadata(
                    title=name, artists=[artist], album=album
                )
                library.add_track(metadata[name], path)
            liked_item = library.list_tracks(query="Song One")[0]
            library.set_favorite(liked_item.id, True)
            liked_item = library.get_track(liked_item.id)

            app.action_switch_tab("library")
            await pilot.pause()
            await pilot.click("#lib-tab-playlists")
            await pilot.pause()
            playlists_table = app.query_one("#library-playlists-table", DataTable)
            assert playlists_table.row_count == 1
            liked_row = playlists_table.get_row_at(0)
            assert liked_row[0] == "+"
            assert liked_row[1] == "Liked Songs"
            assert liked_row[2] == "1 TRACK"

            playlists_table.focus()
            playlists_table.move_cursor(row=0)
            await pilot.press("enter")
            await pilot.pause()
            assert playlists_table.row_count == 2
            assert playlists_table.get_row_at(0)[0] == "-"
            assert "Song One" in str(playlists_table.get_row_at(1)[1])
            playlists_table.move_cursor(row=0)
            await pilot.press("enter")
            await pilot.pause()
            assert playlists_table.row_count == 1
            assert playlists_table.get_row_at(0)[0] == "+"

            await pilot.click("#btn-library-playlist-create")
            await pilot.pause()
            app.screen.query_one("#playlist-name-input", Input).value = "Road Trip"
            await pilot.click("#dialog-action-0")
            await pilot.pause()
            assert library.list_playlists()[0].name == "Road Trip"
            assert playlists_table.row_count == 2
            await pilot.click("#lib-tab-songs")
            await pilot.pause()
            songs_table = app.query_one("#library-table", DataTable)
            song_two_index = next(
                index
                for index, item in enumerate(app.library_items_cache)
                if item.metadata.title == "Song Two"
            )
            songs_table.move_cursor(row=song_two_index)
            app.add_selected_to_playlist()
            playlist = library.list_playlists()[0]
            assert [item.metadata.title for item in library.playlist_tracks(playlist.id)] == [
                "Song Two"
            ]

            await pilot.click("#lib-tab-playlists")
            await pilot.pause()
            playlists_table.move_cursor(row=1)
            app._handle_playlist_row_selected(1)
            await pilot.pause()
            assert playlists_table.row_count == 3
            app._handle_playlist_row_highlighted(2)
            app.remove_selected_playlist_track()
            assert library.playlist_tracks(playlist.id) == []
            assert playlists_table.row_count == 2

            playlists_table.move_cursor(row=1)
            app._handle_playlist_row_highlighted(1)
            app.rename_selected_playlist()
            await pilot.pause()
            app.screen.query_one("#playlist-name-input", Input).value = "Night Drive"
            await pilot.click("#dialog-action-0")
            await pilot.pause()
            assert library.list_playlists()[0].name == "Night Drive"
            playlists_table.move_cursor(row=1)
            app._handle_playlist_row_highlighted(1)
            app.delete_selected_playlist()
            assert library.list_playlists() == []
            assert playlists_table.row_count == 1

            app._handle_playlist_row_highlighted(0)
            app.rename_selected_playlist()
            await pilot.pause()
            assert len(app.screen_stack) == 1
            assert "CANNOT BE RENAMED" in app.query_one(
                "#library-status", Label
            ).render().plain
            app.delete_selected_playlist()
            assert "CANNOT BE DELETED" in app.query_one(
                "#library-status", Label
            ).render().plain
            app._handle_playlist_row_selected(0)
            await pilot.pause()
            app._handle_playlist_row_highlighted(1)
            app.remove_selected_playlist_track()
            assert not any(item.favorite for item in library.list_tracks())

            played = []
            app.start_local_stream = lambda path, track: played.append((path, track))
            app._handle_playlist_row_highlighted(0)
            app.queue_selected_playlist()
            assert len(app.playback_queue.entries) == 0
            assert "PLAYLIST IS EMPTY" in app.query_one(
                "#library-status", Label
            ).render().plain

            library.set_favorite(liked_item.id, True)
            app.refresh_library_table()
            app.selected_playlist_key = "liked"
            app.play_selected_playlist()
            assert app.active_tab == "stream"
            assert played == [(paths["Song One"], metadata["Song One"])]
            assert app.playback_queue.source_label == "Playlist · Liked Songs"

            await pilot.click("#tab-btn-library")
            await pilot.pause()
            await pilot.click("#lib-tab-artists")
            await pilot.pause()
            artists_table = app.query_one("#library-artists-table", DataTable)
            artist_tracks = app.query_one("#library-artist-tracks-table", DataTable)
            assert artists_table.row_count == 2
            assert artists_table.get_row_at(0) == ["Artist A", "2", "2"]
            assert artists_table.get_row_at(1) == ["Artist B", "1", "1"]
            assert artist_tracks.row_count == 2

            app._handle_artist_row_selected(1)
            assert app.library_selected_artist == "Artist B"
            assert artist_tracks.row_count == 1
            played.clear()
            app.play_selected_artist()
            assert played == [(paths["Song Three"], metadata["Song Three"])]
            assert app.playback_queue.source_label == "Artist · Artist B"

            await pilot.click("#tab-btn-library")
            await pilot.pause()
            await pilot.click("#lib-tab-artists")
            await pilot.pause()
            app._handle_artist_row_selected(1)
            app.queue_selected_artist()
            assert len(app.playback_queue.entries) == 2
            assert "FROM ARTIST B" in app.query_one(
                "#library-status", Label
            ).render().plain

            app._handle_artist_row_selected(0)
            artist_tracks.move_cursor(row=1)
            played.clear()
            app.play_selected_artist_track()
            assert played == [(paths["Song Two"], metadata["Song Two"])]

    asyncio.run(verify_library_sections())


def test_library_and_search_queue_visible_results(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_visible_lists():
        app = OpenAudioApp()
        async with app.run_test(size=(100, 36)) as pilot:
            library = app._get_library()
            tracks = []
            for title in ("Alpha", "Beta", "Gamma"):
                path = tmp_path / f"{title.lower()}.mp3"
                path.write_bytes(b"audio")
                track = TrackMetadata(title=title, artists=["Artist"])
                tracks.append(track)
                library.add_track(track, path)

            app.action_switch_tab("library")
            await pilot.pause()
            table = app.query_one("#library-table", DataTable)
            table.move_cursor(row=1)
            played = []
            app.start_local_stream = lambda path, track: played.append((path, track))
            app.play_selected_library_track()
            assert app.active_tab == "stream"
            assert played[-1][1].title == "Beta"
            assert [entry.track.title for entry in app.playback_queue.entries] == [
                "Alpha",
                "Beta",
                "Gamma",
            ]
            assert app.playback_queue.index == 1
            assert app.playback_queue.source_label == "Library · Songs"

            await pilot.click("#tab-btn-library")
            await pilot.pause()
            table.move_cursor(row=2)
            app.queue_selected_library_track()
            assert len(app.playback_queue.entries) == 4
            assert app.playback_queue.entries[-1].track.title == "Gamma"
            assert "ADDED TO QUEUE: GAMMA" in app.query_one(
                "#library-status", Label
            ).render().plain

            await pilot.click("#tab-btn-search")
            await pilot.pause()
            search_tracks = [
                TrackMetadata(title="First", artists=["Artist A"]),
                TrackMetadata(title="Second", artists=["Artist B"]),
            ]
            app._update_search_table(
                [
                    {
                        "index": index,
                        "title": track.title,
                        "artist": track.artist_str,
                        "duration": "03:00",
                        "url": f"https://example.test/{index}",
                        "track": track,
                        "source": "YTMUSIC",
                    }
                    for index, track in enumerate(search_tracks, 1)
                ]
            )
            search_table = app.query_one("#search-data-table", DataTable)
            search_table.move_cursor(row=1)
            started = []
            app.start_stream = lambda track=None: started.append(track)
            app.stream_selected_search_track()
            assert app.active_tab == "stream"
            assert started == [search_tracks[1]]
            assert [entry.track.title for entry in app.playback_queue.entries] == [
                "First",
                "Second",
            ]
            assert app.playback_queue.index == 1
            assert app.playback_queue.source_label == "Search results"
            assert app.query_one("#stream-queue-table", DataTable).row_count == 2

    asyncio.run(verify_visible_lists())
