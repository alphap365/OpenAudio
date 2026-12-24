import asyncio
import threading

import pytest
from textual.widgets import Input, Label
from tui_test_helpers import _click, _wait_for

from openaudio.core.models import DownloadOptions
from openaudio.ui import tui
from openaudio.ui.tui import (
    ActionDialog,
    DialogAction,
    FilenameConflictScreen,
    OpenAudioApp,
)
from openaudio.ui.tui.widgets import PlaylistNameDialog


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
            await _click(pilot, "#dialog-action-0")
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
                response.wait(timeout=5)

            worker = threading.Thread(target=prompt_from_worker)
            worker.start()
            await _wait_for(
                pilot,
                lambda: (
                    len(app.screen_stack) == 2
                    and bool(list(app.screen.query("#dialog-action-1")))
                ),
            )
            await _click(pilot, "#dialog-action-1")
            await asyncio.to_thread(worker.join, timeout=5)

            assert not worker.is_alive()
            assert result == ["duplicate"]

    asyncio.run(verify_worker_prompt())


def test_playlist_name_dialog_validates_empty_and_submits_on_enter(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_dialog():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            results = []
            await app.push_screen(PlaylistNameDialog(), results.append)
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()

            error = app.screen.query_one("#playlist-name-error", Label)
            assert error.display
            assert error.render().plain == "PLAYLIST NAME CANNOT BE EMPTY"
            assert results == []

            app.screen.query_one("#playlist-name-input", Input).value = "Focus Mix"
            await pilot.press("enter")
            await _wait_for(pilot, lambda: results == ["Focus Mix"])
            await _wait_for(pilot, lambda: len(app.screen_stack) == 1)

    asyncio.run(verify_dialog())


def test_action_dialog_escape_returns_cancel_value(monkeypatch):
    monkeypatch.setattr(tui.app, "load_config", lambda: {})
    monkeypatch.setattr(tui.app, "get_download_options", DownloadOptions)

    async def verify_escape():
        app = OpenAudioApp()
        async with app.run_test(size=(80, 30)) as pilot:
            results = []
            dialog = ActionDialog(
                title="Confirm",
                message="Continue?",
                actions=[
                    DialogAction("continue", "Continue"),
                    DialogAction("cancel", "Cancel"),
                ],
                cancel_value="cancel",
            )
            await app.push_screen(dialog, results.append)
            await pilot.pause()
            await pilot.press("escape")
            await _wait_for(pilot, lambda: results == ["cancel"])
            await _wait_for(pilot, lambda: len(app.screen_stack) == 1)

    asyncio.run(verify_escape())


def test_action_dialog_rejects_invalid_actions():
    with pytest.raises(ValueError):
        ActionDialog("Title", "Message", [])
    with pytest.raises(ValueError):
        ActionDialog(
            "Title",
            "Message",
            [
                DialogAction("same", "One"),
                DialogAction("same", "Two"),
            ],
        )
    with pytest.raises(ValueError):
        ActionDialog(
            "Title",
            "Message",
            [DialogAction("confirm", "Confirm")],
            cancel_value="missing",
        )
