import asyncio
from io import BytesIO

from PIL import Image as PILImage

from openaudio.core.models import DownloadOptions, TrackMetadata
from openaudio.ui import tui
from openaudio.ui.tui import (
    AlbumArt,
    LyricLine,
    OpenAudioApp,
    artwork,
    stream,
)
from textual.widgets import Button, Label
from textual.containers import VerticalScroll

from tui_test_helpers import _wait_for, _click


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
            await _wait_for(
                pilot, lambda: len(app._stream_lyric_widgets) == len(lines)
            )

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

            await _click(pilot, toggle)
            assert not full.has_class("hidden")
            assert toggle.label.plain == "HIDE FULL LYRICS"

            await _click(pilot, toggle)
            assert full.has_class("hidden")
            assert toggle.label.plain == "SHOW FULL LYRICS"

    asyncio.run(verify_lyrics())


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
            await _wait_for(
                pilot, lambda: len(app._stream_lyric_widgets) == len(lines)
            )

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
            await _click(pilot, "#toggle-romanize")

            assert app.romanize_lyrics is False
            assert widgets[0].render().plain == "ਜਿੱਤਾਂ ਦੇ ਸ਼ੌਂਕੀ"

            await _click(pilot, "#toggle-romanize")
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
            await _wait_for(
                pilot, lambda: not art.has_class("hidden") and art.region.width > 0
            )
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
            await _wait_for(pilot, lambda: not art.has_class("hidden"))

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
            await _wait_for(
                pilot, lambda: len(app._stream_lyric_widgets) == len(lines)
            )

            target = app._stream_lyric_widgets[1]
            assert isinstance(target, LyricLine)
            assert target.seconds == 5.0

            app._set_stream_lyrics_expanded(True)
            await _click(pilot, target)
            await pilot.pause()

            assert calls == [5.0]
            assert app.query_one("#stream-status", Label).render().plain == (
                "SEEKED TO 00:05"
            )

    asyncio.run(verify_lyric_seek())
