import asyncio

from textual.widgets import Button, Label
from tui_test_helpers import _click

from openaudio.core.models import DownloadOptions
from openaudio.ui import tui
from openaudio.ui.tui import OpenAudioApp


def test_settings_edits_apply_only_after_a_successful_save(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    options = iter((DownloadOptions(format="mp3"), DownloadOptions(format="flac")))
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

            await _click(pilot, "#source-spotify")
            await pilot.pause()
            await _click(pilot, "#fmt-flac")
            await pilot.pause()

            assert app.search_source == "spotify"
            assert app.selected_format == "flac"
            assert app.active_search_source == "auto"
            assert app.download_options.format == "mp3"
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "UNSAVED CHANGES"
            )

            await _click(pilot, "#btn-save-settings")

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
            await _click(pilot, "#source-spotify")
            await pilot.pause()
            await _click(pilot, "#btn-save-settings")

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
            assert (
                app.query_one(".about-version", Label)
                .render()
                .plain.startswith("OpenAudio v")
            )

            await _click(pilot, "#btn-about-issues")
            await pilot.pause()
            assert opened == ["https://github.com/alphap365/OpenAudio/issues/new"]
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "OPENED IN BROWSER"
            )

            await _click(pilot, "#btn-about-github")
            await pilot.pause()
            assert opened[-1] == "https://github.com/alphap365/OpenAudio"

            await _click(pilot, "#btn-about-releases")
            await pilot.pause()
            assert opened[-1] == "https://github.com/alphap365/OpenAudio/releases"

    asyncio.run(verify_about())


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

            await _click(pilot, "#toggle-lyrics")
            await pilot.pause()

            assert not app.query_one("#toggle-save-lrc", Button).disabled

    asyncio.run(verify_dependency())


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
            await _click(pilot, "#toggle-save-m3u")
            await pilot.pause()

            assert app.save_m3u is True
            assert app.query_one("#toggle-save-m3u", Button).label.plain == (
                "SAVE M3U: ON"
            )
            assert app.query_one("#settings-status-label", Label).render().plain == (
                "UNSAVED CHANGES"
            )

            await _click(pilot, "#btn-save-settings")
            assert saved and saved[-1]["save_m3u"] is True

    asyncio.run(verify_toggle())


def test_settings_save_exception_reports_failure_and_preserves_draft(
    monkeypatch,
):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    def fail_save(config):
        raise OSError("disk full")

    monkeypatch.setattr(tui.settings, "save_config", fail_save)

    async def verify_save_failure():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 100)) as pilot:
            app.action_switch_tab("settings")
            await pilot.pause()
            await _click(pilot, "#source-spotify")
            await _click(pilot, "#btn-save-settings")

            status = app.query_one("#settings-status-label", Label)
            assert status.render().plain == "SAVE FAILED"
            assert status.tooltip == "disk full"
            assert app.search_source == "spotify"
            assert app.active_search_source == "auto"
            assert app.config.get("search_source") is None

    asyncio.run(verify_save_failure())
