"""Search tab: live catalog search and result actions."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, List

from textual import work
from textual.widgets import DataTable, Input, Label

from openaudio.core.models import PlaylistInfo
from openaudio.core.pipeline import DownloadPipeline
from openaudio.utils.formatting import format_duration

if TYPE_CHECKING:
    from .app import OpenAudioApp


class SearchTabMixin:
    def _set_search_status(self: "OpenAudioApp", message: str, tone: str = "idle") -> None:
        try:
            label = self.query_one("#search-status", Label)
        except Exception:
            return
        for candidate in ("idle", "busy", "ok", "error"):
            label.remove_class(f"search-status-{candidate}")
        label.add_class(f"search-status-{tone}")
        label.update(message)

    async def _debounced_search(self: "OpenAudioApp", query: str) -> None:
        try:
            await asyncio.sleep(0.25)
            self.execute_live_search(query)
        except asyncio.CancelledError:
            pass

    @work(thread=True)
    def execute_live_search(self: "OpenAudioApp", query: str) -> None:
        try:
            self.app.call_from_thread(
                self._set_search_status, "SEARCHING CATALOG...", "busy"
            )
            playlist = DownloadPipeline.search_tracks(
                query,
                search_source=self.active_search_source,
                limit=10,
            )

            results = []
            for idx, track in enumerate(playlist.tracks, 1):
                duration = (
                    format_duration(track.duration_seconds)
                    if track.duration_seconds
                    else "--:--"
                )
                results.append({
                    "index": idx,
                    "title": track.title,
                    "artist": track.artist_str,
                    "duration": duration,
                    "url": track.youtube_url or track.source_url,
                    "id": track.youtube_id or track.source_id,
                    "track": track,
                    "source": track.source_provider.upper(),
                })

            self.app.call_from_thread(self._update_search_table, results)
        except Exception as exc:
            self.app.call_from_thread(self._on_search_error, str(exc))

    def _on_search_error(self: "OpenAudioApp", message: str) -> None:
        table = self.query_one("#search-data-table", DataTable)
        table.clear()
        self.search_results_cache = []
        self._set_search_status(f"SEARCH FAILED: {message}", "error")

    def _update_search_table(self: "OpenAudioApp", results: List[dict]) -> None:
        table = self.query_one("#search-data-table", DataTable)
        table.clear()
        self.search_results_cache = results

        if results:
            self._set_search_status(f"{len(results)} RESULTS", "ok")
        else:
            self._set_search_status("NO RESULTS FOUND", "error")

        for r in results:
            table.add_row(
                str(r["index"]),
                r["title"],
                r["artist"],
                r["duration"],
                r.get("source", ""),
                key=str(r["index"]),
            )

    def on_data_table_row_selected(self: "OpenAudioApp", event: DataTable.RowSelected) -> None:
        self._set_search_status("SELECTED - USE AN ACTION BUTTON", "idle")

    def stream_selected_search_track(self: "OpenAudioApp") -> None:
        table = self.query_one("#search-data-table", DataTable)
        cursor_row = table.cursor_row
        if (
            not table.row_count
            or cursor_row is None
            or cursor_row < 0
            or cursor_row >= len(self.search_results_cache)
        ):
            self._set_search_status("Select a track to stream", "error")
            return

        track_data = self.search_results_cache[cursor_row]
        track = track_data.get("track")
        url = track_data.get("url")
        self.action_switch_tab("stream")
        if track is not None:
            query = f"{track.artist_str} - {track.title}"
            self.query_one("#stream-track-input", Input).value = query
            self.start_stream(track=track)
        elif url:
            self.query_one("#stream-track-input", Input).value = str(url)
            self.start_stream()
        else:
            self._set_stream_status("Selected result has no playable source", "error")

    def download_selected_search_track(self: "OpenAudioApp") -> None:
        table = self.query_one("#search-data-table", DataTable)
        if not table.row_count:
            return

        cursor_row = table.cursor_row
        if cursor_row is not None and cursor_row < len(self.search_results_cache):
            track_data = self.search_results_cache[cursor_row]
            track = track_data.get("track")
            url = track_data.get("url")

            if track is not None:
                display = (
                    track.youtube_url
                    or track.source_url
                    or f"{track.artist_str} - {track.title}"
                )
                self.action_switch_tab("download")
                input_w = self.query_one("#download-url-input", Input)
                input_w.value = display
                playlist = PlaylistInfo(
                    title=track.title,
                    author=track.primary_artist,
                    cover_url=track.cover_url,
                    tracks=[track],
                    source_url=display,
                    source_type="search",
                )
                self.start_download_task(display, playlist)
            elif url:
                self.action_switch_tab("download")
                input_w = self.query_one("#download-url-input", Input)
                input_w.value = url
                self.start_download_task(url)

