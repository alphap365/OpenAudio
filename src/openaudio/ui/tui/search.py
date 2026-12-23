"""Search tab: live catalog search and result actions."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, List

from textual import work
from textual.widgets import DataTable, Input, Label

from openaudio.core.library import LibraryItem
from openaudio.core.models import PlaylistInfo, TrackMetadata
from openaudio.core.pipeline import DownloadPipeline
from openaudio.utils.formatting import format_duration

from .queue import QueueEntry

if TYPE_CHECKING:
    from .app import OpenAudioApp


class SearchTabMixin:
    def _set_search_status(self: "OpenAudioApp", message: str, tone: str = "idle") -> None:
        label = self.query_one("#search-status", Label)
        for candidate in ("idle", "busy", "ok", "error"):
            label.remove_class(f"search-status-{candidate}")
        label.add_class(f"search-status-{tone}")
        label.update(message)
        label.tooltip = None

    async def _debounced_search(self: "OpenAudioApp", query: str) -> None:
        try:
            await asyncio.sleep(0.25)
            self.execute_live_search(query)
        except asyncio.CancelledError:
            pass

    def execute_live_search(self: "OpenAudioApp", query: str):
        """Start a live search and return the Textual worker handling it."""
        self._search_generation = getattr(self, "_search_generation", 0) + 1
        generation = self._search_generation
        return self._run_live_search(query, generation)

    def _set_search_status_if_current(
        self: "OpenAudioApp", generation: int, message: str, tone: str = "idle"
    ) -> None:
        if generation != self._search_generation:
            return
        self._set_search_status(message, tone)

    def _update_search_table_if_current(
        self: "OpenAudioApp",
        generation: int,
        results: List[dict],
        status_message: str | None = None,
        tone: str | None = None,
        tooltip: str | None = None,
    ) -> None:
        if generation != self._search_generation:
            return
        self._update_search_table(results, status_message, tone, tooltip)

    def _on_search_error_if_current(
        self: "OpenAudioApp", generation: int, message: str
    ) -> None:
        if generation != self._search_generation:
            return
        self._on_search_error(message)

    @work(thread=True)
    def _run_live_search(
        self: "OpenAudioApp", query: str, generation: int
    ) -> None:
        local_results = []
        local_error = None
        try:
            self._call_ui(
                self._set_search_status_if_current,
                generation,
                "SEARCHING LOCAL LIBRARY AND CATALOG...",
                "busy",
            )
            for item in self._get_library().list_tracks(query, limit=10):
                if item.path is None or not item.path.is_file():
                    continue
                local_results.append(self._local_search_result(item))
        except Exception as exc:
            local_error = str(exc)

        try:
            cookie_file = self.config.get("cookie_file")
            if cookie_file:
                playlist = DownloadPipeline.search_tracks(
                    query,
                    search_source=self.active_search_source,
                    limit=10,
                    cookie_file=cookie_file,
                )
            else:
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
                    "is_local": False,
                })

            results = local_results + results
            if local_error:
                status = (
                    f"{len(results) - len(local_results)} ONLINE RESULTS · "
                    "LOCAL LIBRARY UNAVAILABLE"
                )
                self._call_ui(
                    self._update_search_table_if_current,
                    generation,
                    results,
                    status,
                    "error",
                    local_error,
                )
            else:
                self._call_ui(
                    self._update_search_table_if_current, generation, results
                )
        except Exception as exc:
            if local_results:
                self._call_ui(
                    self._update_search_table_if_current,
                    generation,
                    local_results,
                    f"{len(local_results)} LOCAL RESULTS · CATALOG UNAVAILABLE",
                    "error",
                    str(exc),
                )
            else:
                message = str(exc)
                if local_error:
                    message = f"LOCAL LIBRARY FAILED: {local_error}; {message}"
                self._call_ui(
                    self._on_search_error_if_current, generation, message
                )

    @staticmethod
    def _local_search_result(item: LibraryItem) -> dict:
        metadata = item.metadata
        return {
            "index": 0,
            "title": metadata.title,
            "artist": metadata.artist_str,
            "duration": (
                format_duration(metadata.duration_seconds)
                if metadata.duration_seconds
                else "--:--"
            ),
            "url": metadata.source_url,
            "id": str(item.id),
            "track": metadata,
            "source": "LOCAL",
            "is_local": True,
            "library_item": item,
        }

    def _on_search_error(self: "OpenAudioApp", message: str) -> None:
        table = self.query_one("#search-data-table", DataTable)
        table.clear()
        self.search_results_cache = []
        self._set_search_status(f"SEARCH FAILED: {message}", "error")

    def _update_search_table(
        self: "OpenAudioApp",
        results: List[dict],
        status_message: str | None = None,
        tone: str | None = None,
        tooltip: str | None = None,
    ) -> None:
        table = self.query_one("#search-data-table", DataTable)
        table.clear()
        self.search_results_cache = results

        for index, result in enumerate(results, 1):
            result["index"] = index

        if status_message is not None:
            self._set_search_status(status_message, tone or "ok")
            self.query_one("#search-status", Label).tooltip = tooltip
        elif results:
            local_count = sum(bool(result.get("is_local")) for result in results)
            status = f"{len(results)} RESULTS"
            if local_count:
                status += f" · {local_count} LOCAL"
            self._set_search_status(status, "ok")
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
        table_id = event.data_table.id
        row = event.data_table.cursor_row
        if table_id == "search-data-table":
            self._set_search_status("SELECTED - USE AN ACTION BUTTON", "idle")
        elif table_id == "stream-queue-table":
            if row is not None:
                self._play_queue_row(row)
        elif table_id == "library-playlists-table":
            if row is not None:
                self._handle_playlist_row_selected(row)
        elif table_id == "library-artists-table":
            if row is not None:
                self._handle_artist_row_selected(row)
        elif table_id == "library-artist-tracks-table":
            if row is not None:
                self._handle_artist_track_row_selected(row)

    def on_data_table_row_highlighted(
        self: "OpenAudioApp", event: DataTable.RowHighlighted
    ) -> None:
        row = event.data_table.cursor_row
        if row is None:
            return
        if event.data_table.id == "library-artists-table":
            self._handle_artist_row_highlighted(row)
        elif event.data_table.id == "library-playlists-table":
            self._handle_playlist_row_highlighted(row)

    def _entry_from_search_result(self: "OpenAudioApp", result: dict) -> QueueEntry:
        library_item = result.get("library_item")
        if isinstance(library_item, LibraryItem):
            return self._entry_from_library_item(library_item)
        track = result.get("track")
        if isinstance(track, TrackMetadata):
            return QueueEntry(track=track)
        url = result.get("url")
        artist = str(result.get("artist") or "").strip()
        metadata = TrackMetadata(
            title=str(result.get("title") or url or "Unknown title"),
            artists=[artist] if artist else [],
            source_url=str(url) if url else None,
            source_provider=str(result.get("source") or "search").lower(),
        )
        return QueueEntry(track=metadata, query=str(url) if url else None)

    def _entries_from_search_results(
        self: "OpenAudioApp", results: List[dict]
    ) -> List[QueueEntry]:
        return [self._entry_from_search_result(result) for result in results]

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

        entries = self._entries_from_search_results(self.search_results_cache)
        self.action_switch_tab("stream")
        self.play_entries(entries, cursor_row, "Search results")

    def download_selected_search_track(self: "OpenAudioApp") -> None:
        table = self.query_one("#search-data-table", DataTable)
        if not table.row_count:
            return

        cursor_row = table.cursor_row
        if cursor_row is not None and cursor_row < len(self.search_results_cache):
            track_data = self.search_results_cache[cursor_row]
            if track_data.get("is_local"):
                self._set_search_status("TRACK IS ALREADY IN YOUR LIBRARY", "ok")
                return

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

