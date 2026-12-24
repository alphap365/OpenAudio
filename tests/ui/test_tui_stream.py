import asyncio
import threading

from PIL import Image as PILImage
from textual.widgets import (
    Button,
    DataTable,
    Input,
    Label,
)
from tui_test_helpers import _click, _FakeQueueSession

from openaudio.core.models import DownloadOptions, TrackMetadata
from openaudio.ui import tui
from openaudio.ui.tui import AlbumArt, OpenAudioApp, SeekBar
from openaudio.ui.tui.queue import QueueEntry


def test_stream_file_url_input_plays_local_audio_and_queues_it(monkeypatch, tmp_path):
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
            assert (
                app.query_one("#stream-queue-source", Label).render().plain
                == "PLAYING FROM: Local file"
            )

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
            assert (
                app.query_one("#stream-status", Label).render().plain
                == "SEEKED TO 00:25"
            )

            calls.clear()
            await _click(
                pilot,
                seek_bar,
                offset=(seek_bar.size.width - 1, 0),
            )
            await pilot.pause()
            assert calls == [100]

    asyncio.run(verify_seek_controls())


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
                lambda query, generation, track=None, preserve_queue=False: (
                    worker_calls.append((query, track, preserve_queue))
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
            await _click(pilot, button)
            await pilot.pause()
            assert worker_calls[-1] == ("query", None, False)
            assert button.label.plain == "PLAY"
            assert button.disabled is True
            assert stop_button.label.plain == "CANCEL"
            assert not stop_button.has_class("hidden")
            assert stop_button.disabled is False

            await _click(pilot, stop_button)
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

            await _click(pilot, button)
            assert session.state == session.vlc.State.Paused
            assert button.label.plain == "RESUME"
            assert stop_button.label.plain == "STOP"
            assert not stop_button.has_class("hidden")
            assert app.query_one("#stream-status", Label).render().plain == "PAUSED"

            await _click(pilot, button)
            await pilot.pause()
            assert session.state == session.vlc.State.Playing
            assert button.label.plain == "PAUSE"
            assert app.query_one("#stream-status", Label).render().plain == "PLAYING"

            await _click(pilot, stop_button)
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

            await _click(pilot, "#btn-stream-shuffle")
            assert app.playback_queue.shuffle
            assert app.query_one("#btn-stream-shuffle", Button).label.plain == (
                "SHUFFLE: ON"
            )
            await _click(pilot, "#btn-stream-shuffle")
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
                lambda query, generation, track=None, preserve_queue=False: (
                    worker_calls.append((query, track, preserve_queue))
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


def test_stale_stream_events_are_ignored(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_stale_callbacks():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 40)) as pilot:
            app.action_switch_tab("stream")
            app._stream_generation += 1
            stale_generation = app._stream_generation - 1

            class StaleSession:
                closed = False

                def close(self):
                    self.closed = True

            session = StaleSession()
            track = TrackMetadata(title="Stale Song", artists=["Artist"])
            app._on_stream_ready(session, track, stale_generation)
            assert session.closed
            assert app.stream_session is None
            assert app.query_one("#stream-header", Label).render().plain == (
                "STREAM A TRACK"
            )
            assert app.query_one("#stream-track-label", Label).has_class("hidden")

            app._set_stream_status("IDLE STATE", "idle")
            app._on_stream_error("stale failure", stale_generation)
            assert app.query_one("#stream-status", Label).render().plain == (
                "IDLE STATE"
            )

            app._on_stream_lyrics_ready([(0.0, "Stale lyric")], None, stale_generation)
            assert app.query_one("#stream-lyrics-preview", Label).has_class("hidden")
            assert app._stream_lyrics == []

            app._on_stream_artwork_ready(
                PILImage.new("RGB", (10, 10), color="red"),
                stale_generation,
                24,
                12,
            )
            art = app.query_one("#stream-art", AlbumArt)
            assert art.has_class("hidden")
            assert art.image is None
            await pilot.pause()

    asyncio.run(verify_stale_callbacks())


def test_app_teardown_survives_stream_close_error_and_cancels_work(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_teardown():
        app = OpenAudioApp()
        state = {}

        async with app.run_test(size=(80, 40)) as pilot:

            class FailingSession:
                def close(self):
                    state["closed"] = True
                    raise RuntimeError("VLC already closed")

            app.stream_session = FailingSession()
            cancel_event = threading.Event()
            pause_event = threading.Event()
            pause_event.set()
            app.download_cancel_event = cancel_event
            app.download_pause_event = pause_event

            async def pending_search():
                await asyncio.sleep(60)

            debounce = asyncio.create_task(pending_search())
            app.search_debounce_task = debounce
            await pilot.pause()

        await asyncio.sleep(0)
        assert state["closed"] is True
        assert cancel_event.is_set()
        assert not pause_event.is_set()
        assert app.search_debounce_task is None
        assert debounce.cancelled()

    asyncio.run(verify_teardown())


def test_quit_action_survives_failing_stream_close(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_quit():
        app = OpenAudioApp()
        closed = []

        async with app.run_test(size=(80, 40)) as pilot:

            class FailingSession:
                def close(self):
                    closed.append(True)
                    raise RuntimeError("VLC already closed")

            app.stream_session = FailingSession()
            app.action_quit_app()
            await pilot.pause()

        assert closed == [True]

    asyncio.run(verify_quit())


def test_worker_ui_dispatch_drops_callbacks_during_shutdown_race(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_dispatch():
        app = OpenAudioApp()
        calls = []

        async with app.run_test(size=(80, 40)):

            def fail_dispatch(callback, *args, **kwargs):
                raise RuntimeError("App is not running")

            app.call_from_thread = fail_dispatch
            assert app._call_ui(calls.append, 1) is False
            assert calls == []

        def must_not_dispatch(callback, *args, **kwargs):
            raise AssertionError("teardown must not dispatch new UI callbacks")

        app.call_from_thread = must_not_dispatch
        assert app._call_ui(calls.append, 2) is False
        assert calls == []

    asyncio.run(verify_dispatch())
