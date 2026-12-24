import asyncio
import itertools

from textual.widgets import Button, DataTable, Input
from tui_test_helpers import _click, _wait_for

from openaudio.core.models import DownloadOptions
from openaudio.ui import tui
from openaudio.ui.tui import OpenAudioApp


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
                assert bar.region.bottom - 1 > max(region.bottom for region in regions)
                assert all(region.x >= 0 for region in regions)
                assert all(region.right <= width for region in regions)
                assert all(
                    left.right < right.x for left, right in itertools.pairwise(regions)
                )
                assert regions[0].x + regions[-1].right == width
                assert len(app.query("#mini-player")) == 0

    asyncio.run(verify_layout())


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

            await _click(pilot, "#lib-tab-playlists")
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
                assert (
                    app.query_one(f"#{widget_id}").region.bottom <= pane.region.bottom
                )

            await _click(pilot, "#lib-tab-artists")
            await pilot.pause()
            assert pane.max_scroll_y == 0
            for widget_id in (
                "library-artists-table",
                "library-artist-tracks-table",
                "btn-artist-play",
                "btn-artist-queue",
            ):
                assert (
                    app.query_one(f"#{widget_id}").region.bottom <= pane.region.bottom
                )

    asyncio.run(verify_compact_layout())


def test_expanded_lyrics_keep_the_stream_card_frame_inside_the_pane(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_frame():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 24)) as pilot:
            app.action_switch_tab("stream")
            lines = [(index * 5.0, f"Lyric line {index}") for index in range(1, 30)]
            app._on_stream_lyrics_ready(lines, None, app._stream_generation)
            await _wait_for(pilot, lambda: len(app._stream_lyric_widgets) == len(lines))

            app._set_stream_lyrics_expanded(True)
            await _wait_for(
                pilot, lambda: app.query_one(".stream-card").max_scroll_y > 0
            )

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

            await _click(pilot, "#btn-stream-queue-toggle")
            await pilot.pause()
            assert not panel.has_class("hidden")
            assert not card.display
            assert panel.region.x >= pane.region.x
            assert panel.region.right <= pane.region.right
            assert panel.region.bottom <= pane.region.bottom
            assert panel.max_scroll_y > 0

            await _click(pilot, "#btn-stream-queue-close")
            await pilot.pause()
            assert panel.has_class("hidden")
            assert card.display

    asyncio.run(verify_layout())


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
                            for left, right in itertools.pairwise(regions)
                        )

    asyncio.run(verify_layout())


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
