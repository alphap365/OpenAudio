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
from textual.widgets import Button, DataTable, Input, Label, ProgressBar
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

            await pilot.click("#btn-library-playlists")
            assert app.query_one("#library-playlist-panel").display
            app.query_one("#library-playlist-name", Input).value = "Road Trip"
            app.create_library_playlist()
            table.move_cursor(row=0)
            app.add_selected_to_playlist()
            playlist = app._get_library().list_playlists()[0]
            assert playlist.name == "Road Trip"
            assert playlist.track_count == 1
            await pilot.click("#btn-library-playlists")
            assert app.query_one("#library-playlist-panel").has_class("hidden")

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
                "btn-library-scan",
                "btn-library-play",
                "btn-library-playlists",
            ):
                widget = app.query_one(f"#{widget_id}")
                assert widget.region.bottom <= pane.region.bottom
            assert app.query_one("#library-playlist-panel").has_class("hidden")

            await pilot.click("#btn-library-playlists")
            await pilot.pause()
            assert pane.max_scroll_y == 0
            for widget_id in (
                "library-playlist-name",
                "btn-library-playlist-create",
                "library-playlist-select",
                "btn-library-playlist-add",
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
            assert app.query_one("#btn-stream-play", Button)
            assert app.query_one("#btn-stream-pause", Button).disabled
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
