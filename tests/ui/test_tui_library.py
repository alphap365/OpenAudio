import asyncio

from textual.widgets import (
    Button,
    DataTable,
    Input,
    Label,
    Static,
)
from tui_test_helpers import _click, _wait_for_worker

from openaudio.core.library import ScanFailure, ScanResult
from openaudio.core.models import DownloadOptions, TrackMetadata
from openaudio.ui import tui
from openaudio.ui.tui import OpenAudioApp


def test_library_tab_filters_favorites_and_plays_local_tracks(monkeypatch, tmp_path):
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

            await _click(pilot, "#lib-tab-playlists")
            await pilot.pause()
            assert app.query_one("#library-playlists-panel").display
            assert app.query_one("#library-songs-panel").has_class("hidden")
            await _click(pilot, "#btn-library-playlist-create")
            await pilot.pause()
            app.screen.query_one("#playlist-name-input", Input).value = "Road Trip"
            await _click(pilot, "#dialog-action-0")
            await pilot.pause()
            playlist = app._get_library().list_playlists()[0]
            assert playlist.name == "Road Trip"
            assert playlist.track_count == 0
            await _click(pilot, "#lib-tab-songs")
            await pilot.pause()
            table.move_cursor(row=0)
            app.add_selected_to_playlist()
            assert app._get_library().list_playlists()[0].track_count == 1
            await _click(pilot, "#lib-tab-playlists")
            assert app.query_one("#library-playlists-panel").display
            await _click(pilot, "#lib-tab-songs")
            await pilot.pause()
            assert app.query_one("#library-songs-panel").display

            played = []
            app.start_local_stream = lambda path, track: played.append((path, track))
            await _click(pilot, "#btn-library-play")
            assert app.active_tab == "stream"
            assert played == [(local_path, metadata)]

    asyncio.run(verify_library_tab())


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


def test_library_playlist_search_create_dialog_and_shift_delete(monkeypatch, tmp_path):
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

            await _click(pilot, "#lib-tab-playlists")
            await pilot.pause()

            await _click(pilot, "#btn-library-playlist-create")
            await pilot.pause()
            assert len(app.screen_stack) == 2
            assert (
                app.screen.query_one(".dialog-title", Static).render().plain
                == "Name of the Playlist"
            )
            assert (
                app.screen.query_one("#dialog-action-1", Button).label.plain == "CANCEL"
            )
            assert (
                app.screen.query_one("#dialog-action-0", Button).label.plain == "CREATE"
            )
            await _click(pilot, "#dialog-action-1")
            await pilot.pause()
            assert len(app.screen_stack) == 1
            assert app._get_library().list_playlists() == []

            for name in ("Road Trip", "Focus Mix"):
                await _click(pilot, "#btn-library-playlist-create")
                await pilot.pause()
                app.screen.query_one("#playlist-name-input", Input).value = name
                await _click(pilot, "#dialog-action-0")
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
            assert (
                "DELETED PLAYLIST: ROAD TRIP"
                in app.query_one("#library-status", Label).render().plain
            )

            table.move_cursor(row=0)
            await pilot.pause()
            await pilot.press("shift+delete")
            await pilot.pause()
            assert len(app._get_library().list_playlists()) == 1
            assert (
                "CANNOT BE DELETED"
                in app.query_one("#library-status", Label).render().plain
            )

    asyncio.run(verify_playlist_controls())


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
            await _click(pilot, "#lib-tab-playlists")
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

            await _click(pilot, "#btn-library-playlist-create")
            await pilot.pause()
            app.screen.query_one("#playlist-name-input", Input).value = "Road Trip"
            await _click(pilot, "#dialog-action-0")
            await pilot.pause()
            assert library.list_playlists()[0].name == "Road Trip"
            assert playlists_table.row_count == 2
            await _click(pilot, "#lib-tab-songs")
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
            assert [
                item.metadata.title for item in library.playlist_tracks(playlist.id)
            ] == ["Song Two"]

            await _click(pilot, "#lib-tab-playlists")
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
            await _click(pilot, "#dialog-action-0")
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
            assert (
                "CANNOT BE RENAMED"
                in app.query_one("#library-status", Label).render().plain
            )
            app.delete_selected_playlist()
            assert (
                "CANNOT BE DELETED"
                in app.query_one("#library-status", Label).render().plain
            )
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
            assert (
                "PLAYLIST IS EMPTY"
                in app.query_one("#library-status", Label).render().plain
            )

            library.set_favorite(liked_item.id, True)
            app.refresh_library_table()
            app.selected_playlist_key = "liked"
            app.play_selected_playlist()
            assert app.active_tab == "stream"
            assert played == [(paths["Song One"], metadata["Song One"])]
            assert app.playback_queue.source_label == "Playlist · Liked Songs"

            await _click(pilot, "#tab-btn-library")
            await pilot.pause()
            await _click(pilot, "#lib-tab-artists")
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

            await _click(pilot, "#tab-btn-library")
            await pilot.pause()
            await _click(pilot, "#lib-tab-artists")
            await pilot.pause()
            app._handle_artist_row_selected(1)
            app.queue_selected_artist()
            assert len(app.playback_queue.entries) == 2
            assert (
                "FROM ARTIST B"
                in app.query_one("#library-status", Label).render().plain
            )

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

            await _click(pilot, "#tab-btn-library")
            await pilot.pause()
            table.move_cursor(row=2)
            app.queue_selected_library_track()
            assert len(app.playback_queue.entries) == 4
            assert app.playback_queue.entries[-1].track.title == "Gamma"
            assert (
                "ADDED TO QUEUE: GAMMA"
                in app.query_one("#library-status", Label).render().plain
            )

            await _click(pilot, "#tab-btn-search")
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


def test_library_scan_worker_reports_completion_and_failures(monkeypatch, tmp_path):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(
        tui.app,
        "get_download_options",
        lambda: DownloadOptions(output_dir=tmp_path),
    )

    async def verify_scan():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            app.action_switch_tab("library")
            failure_path = tmp_path / "broken.mp3"
            library = app._get_library()
            result = ScanResult(
                indexed=2,
                unchanged=3,
                failures=(ScanFailure(path=failure_path, error="bad tags"),),
            )
            monkeypatch.setattr(library, "scan", lambda: result)

            worker = app.scan_library_folder()
            await _wait_for_worker(pilot, worker)

            status = app.query_one("#library-status", Label)
            assert status.render().plain == (
                "SCAN COMPLETE · 2 INDEXED · 3 UNCHANGED · 1 FAILED"
            )
            assert status.tooltip == f"{failure_path}: bad tags"

    asyncio.run(verify_scan())
