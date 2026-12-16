"""Settings tab: draft toggles and persistence."""

from __future__ import annotations

import webbrowser
from typing import TYPE_CHECKING, Dict, Optional

from textual.widgets import Button, Input, Label

from openaudio.core.config import CONFIG_FILE, get_download_options, save_config
from openaudio.utils.system import get_default_music_dir

if TYPE_CHECKING:
    from .app import OpenAudioApp

REPO_URL = "https://github.com/alphap365/OpenAudio"
ABOUT_LINKS: Dict[str, str] = {
    "github": REPO_URL,
    "issues": f"{REPO_URL}/issues/new",
    "releases": f"{REPO_URL}/releases",
}


class SettingsTabMixin:
    def _set_settings_status(
        self: "OpenAudioApp", message: str, tone: str = "success", clear_after: Optional[float] = None
    ) -> None:
        if self._settings_status_timer is not None:
            self._settings_status_timer.stop()
            self._settings_status_timer = None

        label = self.query_one("#settings-status-label", Label)
        label.remove_class("settings-status-pending")
        label.remove_class("settings-status-error")
        if tone in ("pending", "error"):
            label.add_class(f"settings-status-{tone}")
        label.update(message)

        if clear_after is not None:
            self._settings_status_timer = self.set_timer(
                clear_after, self._clear_settings_status
            )

    def _mark_settings_unsaved(self: "OpenAudioApp") -> None:
        self.query_one("#settings-status-label", Label).tooltip = None
        self._set_settings_status("UNSAVED CHANGES", "pending")

    def _clear_settings_status(self: "OpenAudioApp") -> None:
        label = self.query_one("#settings-status-label", Label)
        label.remove_class("settings-status-pending")
        label.remove_class("settings-status-error")
        label.update("")
        self._settings_status_timer = None

    def _update_toggle_style(self: "OpenAudioApp", btn: Button, is_active: bool) -> None:
        if is_active:
            btn.remove_class("toggle-btn")
            btn.add_class("toggle-btn-active")
        else:
            btn.remove_class("toggle-btn-active")
            btn.add_class("toggle-btn")

    def save_settings_from_ui(self: "OpenAudioApp") -> None:
        out_val = self.query_one("#setting-output-dir", Input).value.strip()

        config_to_save = dict(self.config)
        config_to_save["format"] = self.selected_format
        config_to_save["bitrate"] = self.selected_bitrate
        config_to_save["output_dir"] = out_val or str(get_default_music_dir())
        config_to_save["embed_cover"] = self.embed_cover
        config_to_save["fetch_lyrics"] = self.fetch_lyrics
        config_to_save["romanize_lyrics"] = self.romanize_lyrics
        config_to_save["save_lrc"] = self.save_lrc
        config_to_save["save_m3u"] = self.save_m3u
        config_to_save["overwrite"] = self.overwrite
        config_to_save["concurrent_downloads"] = self.concurrent_downloads
        config_to_save["fill_missing_metadata"] = self.fill_missing_metadata
        config_to_save["auto_index_downloads"] = self.auto_index_downloads
        config_to_save["auto_save_playlists"] = self.auto_save_playlists
        config_to_save["scan_library_on_start"] = self.scan_library_on_start
        config_to_save["search_source"] = self.search_source

        try:
            saved_path = save_config(config_to_save)
        except (OSError, TypeError, ValueError) as exc:
            status = self.query_one("#settings-status-label", Label)
            status.tooltip = str(exc)
            self._set_settings_status("SAVE FAILED", "error")
            return

        if saved_path != CONFIG_FILE:
            status = self.query_one("#settings-status-label", Label)
            status.tooltip = (
                f"Fallback config: {saved_path}"
                if saved_path is not None
                else "Could not write the config or fallback file."
            )
            self._set_settings_status(
                "NOT APPLIED: SAVE FAILED", "error"
            )
            return

        self.config = config_to_save
        self.active_search_source = self.search_source
        self.download_options = get_download_options()

        self.query_one("#settings-status-label", Label).tooltip = None
        self._set_settings_status("✓ SETTINGS SAVED", clear_after=2.5)

    def _open_about_link(self: "OpenAudioApp", kind: str) -> None:
        url = ABOUT_LINKS.get(kind)
        if url is None:
            return
        try:
            opened = webbrowser.open(url)
        except Exception:
            opened = False
        if opened:
            self._set_settings_status("OPENED IN BROWSER")
        else:
            status = self.query_one("#settings-status-label", Label)
            status.tooltip = f"Could not open: {url}"
            self._set_settings_status("COULD NOT OPEN BROWSER", "error")

