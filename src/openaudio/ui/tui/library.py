"""Local library actions and metadata repair workflows."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from textual import work
from textual.widgets import Button, DataTable, Input, Label, Select

from openaudio.core.library import (
    LibraryItem,
    MetadataRepairResult,
    MusicLibrary,
    ScanResult,
)
from openaudio.utils.formatting import format_duration

if TYPE_CHECKING:
    from .app import OpenAudioApp


class LibraryTabMixin:
    def toggle_library_playlists(self: "OpenAudioApp") -> None:
        panel = self.query_one("#library-playlist-panel")
        button = self.query_one("#btn-library-playlists", Button)
        pane = self.query_one("#pane-library")
        if panel.has_class("hidden"):
            panel.remove_class("hidden")
            pane.add_class("library-playlists-open")
            button.label = "HIDE"
            self.query_one("#library-playlist-name", Input).focus()
        else:
            panel.add_class("hidden")
            pane.remove_class("library-playlists-open")
            button.label = "PLAYLISTS"
            button.focus()

    def _get_library(self: "OpenAudioApp") -> MusicLibrary:
        output_dir = Path(self.download_options.output_dir).expanduser().resolve()
        with self._library_lock:
            if self.library is None or self.library.root != output_dir:
                self.library = MusicLibrary(output_dir)
            return self.library

    def refresh_library_table(
        self: "OpenAudioApp", query: str | None = None
    ) -> None:
        if query is None:
            query = self.query_one("#library-search-input", Input).value
        try:
            library = self._get_library()
            items = library.list_tracks(query)
            playlists = library.list_playlists()
            total_tracks = library.track_count()
        except Exception as exc:
            self._set_library_status(f"LIBRARY ERROR: {exc}", error=True)
            return

        table = self.query_one("#library-table", DataTable)
        table.clear()
        self.library_items_cache = items
        for index, item in enumerate(items, 1):
            metadata = item.metadata
            table.add_row(
                str(index),
                metadata.title,
                metadata.artist_str,
                metadata.album,
                format_duration(metadata.duration_seconds)
                if metadata.duration_seconds
                else "--:--",
                key=str(item.id),
            )
        track_label = "TRACK" if total_tracks == 1 else "TRACKS"
        if items and query.strip():
            match_label = "MATCH" if len(items) == 1 else "MATCHES"
            status = (
                f"{len(items)} {match_label} · "
                f"{total_tracks} {track_label}"
            )
        elif items:
            status = f"{total_tracks} {track_label}"
        elif query.strip():
            status = f"NO MATCHES · {total_tracks} {track_label}"
        else:
            status = "NO TRACKS INDEXED · SCAN TO ADD MUSIC"
        self._set_library_status(status)
        self.query_one("#library-playlist-select", Select).set_options(
            [
                (f"{playlist.name} ({playlist.track_count})", playlist.id)
                for playlist in playlists
            ]
        )

    def create_library_playlist(self: "OpenAudioApp") -> None:
        name = self.query_one("#library-playlist-name", Input).value.strip()
        if not name:
            self._set_library_status("ENTER A PLAYLIST NAME FIRST", error=True)
            return
        try:
            playlist_id = self._get_library().create_playlist(name)
        except Exception as exc:
            self._set_library_status(f"COULD NOT CREATE PLAYLIST: {exc}", error=True)
            return
        self.query_one("#library-playlist-name", Input).value = ""
        self.refresh_library_table()
        self.query_one("#library-playlist-select", Select).value = playlist_id
        self._set_library_status(f"CREATED PLAYLIST: {name.upper()}")

    def _set_library_status(
        self: "OpenAudioApp", message: str, *, error: bool = False
    ) -> None:
        label = self.query_one("#library-status", Label)
        label.update(message)
        label.set_class(error, "library-status-error")

    def _play_library_item(
        self: "OpenAudioApp", item: LibraryItem
    ) -> None:
        self.action_switch_tab("stream")
        if item.path and item.path.is_file():
            self.start_local_stream(item.path, item.metadata)
            return
        self.query_one("#stream-track-input", Input).value = (
            item.metadata.source_url or f"{item.metadata.artist_str} - {item.metadata.title}"
        )
        self.start_stream(track=item.metadata)

    @work(thread=True)
    def scan_library_folder(self: "OpenAudioApp") -> None:
        self.app.call_from_thread(self._on_library_scan_started)
        try:
            result = self._get_library().scan()
        except Exception as exc:
            self.app.call_from_thread(self._on_library_scan_error, str(exc))
            return
        self.app.call_from_thread(self._on_library_scan_complete, result)

    def _on_library_scan_started(self: "OpenAudioApp") -> None:
        self._set_library_status("SCANNING LIBRARY...")

    def _on_library_scan_error(
        self: "OpenAudioApp", error: str
    ) -> None:
        self._set_library_status(f"SCAN FAILED: {error}", error=True)

    def _on_library_scan_complete(
        self: "OpenAudioApp", result: ScanResult
    ) -> None:
        message = (
            f"SCAN COMPLETE · {result.indexed} INDEXED · "
            f"{result.unchanged} UNCHANGED · {len(result.failures)} FAILED"
        )
        self.refresh_library_table()
        self._set_library_status(message, error=bool(result.failures))
        if result.failures:
            self.query_one("#library-status", Label).tooltip = "\n".join(
                f"{failure.path}: {failure.error}" for failure in result.failures[:8]
            )
        else:
            self.query_one("#library-status", Label).tooltip = None

    def _selected_library_item(
        self: "OpenAudioApp",
    ) -> LibraryItem | None:
        table = self.query_one("#library-table", DataTable)
        row = table.cursor_row
        if row is None or not 0 <= row < len(self.library_items_cache):
            self._set_library_status("SELECT A TRACK FIRST", error=True)
            return None
        return self.library_items_cache[row]

    def play_selected_library_track(self: "OpenAudioApp") -> None:
        item = self._selected_library_item()
        if item is None:
            return
        self._play_library_item(item)

    def toggle_selected_library_favorite(self: "OpenAudioApp") -> None:
        item = self._selected_library_item()
        if item is None:
            return
        try:
            self._get_library().set_favorite(item.id, not item.favorite)
        except Exception as exc:
            self._set_library_status(f"COULD NOT UPDATE FAVORITE: {exc}", error=True)
            return
        self.refresh_library_table()
        self._set_library_status(
            "REMOVED FROM FAVORITES" if item.favorite else "SAVED TO FAVORITES"
        )

    def add_selected_to_playlist(self: "OpenAudioApp") -> None:
        item = self._selected_library_item()
        if item is None:
            return
        name = self.query_one("#library-playlist-name", Input).value.strip()
        selected_playlist = self.query_one("#library-playlist-select", Select).value
        if (
            selected_playlist is not Select.NULL
            and not isinstance(selected_playlist, (int, str))
        ):
            self._set_library_status("SELECTED PLAYLIST IS INVALID", error=True)
            return
        try:
            if isinstance(selected_playlist, (int, str)):
                playlist_id = int(selected_playlist)
                playlist = next(
                    (
                        playlist
                        for playlist in self._get_library().list_playlists()
                        if playlist.id == playlist_id
                    ),
                    None,
                )
                if playlist is None:
                    self._set_library_status("SELECTED PLAYLIST NO LONGER EXISTS", error=True)
                    return
                name = playlist.name
            else:
                if not name:
                    self._set_library_status(
                        "ENTER A PLAYLIST NAME FIRST", error=True
                    )
                    return
                playlist_id = self._get_library().create_playlist(name)
            added = self._get_library().add_to_playlist(playlist_id, item.id)
        except Exception as exc:
            self._set_library_status(f"COULD NOT SAVE PLAYLIST: {exc}", error=True)
            return
        self._set_library_status(
            f"ADDED TO {name.upper()}" if added else f"ALREADY IN {name.upper()}"
        )

    def repair_selected_metadata(self: "OpenAudioApp") -> None:
        item = self._selected_library_item()
        if item is None:
            return
        self._repair_metadata_worker(item)

    @work(thread=True)
    def _repair_metadata_worker(
        self: "OpenAudioApp", item: LibraryItem
    ) -> None:
        try:
            if item.path is not None and item.path.is_file():
                result = self._get_library().repair_metadata(
                    item.path, apply_to_file=True
                )
            else:
                from openaudio.core.enrichment import MetadataEnricher

                metadata = item.metadata
                before = metadata.__dict__.copy()
                MetadataEnricher.enrich(metadata, enabled=True, deep=True)
                fields = tuple(
                    key for key, value in before.items() if value != getattr(metadata, key)
                )
                if fields:
                    self._get_library().add_track(metadata)
                result = MetadataRepairResult(metadata, fields, False)
        except Exception as exc:
            self.app.call_from_thread(
                self._set_library_status, f"METADATA LOOKUP FAILED: {exc}", error=True
            )
            return
        self.app.call_from_thread(self._on_metadata_repair_complete, result)

    def _on_metadata_repair_complete(
        self: "OpenAudioApp", result: MetadataRepairResult
    ) -> None:
        self.refresh_library_table()
        if result.fields:
            applied = " AND TAGS UPDATED" if result.applied else " SAVED TO LIBRARY"
            self._set_library_status(
                f"FILLED {', '.join(result.fields).upper()}{applied}"
            )
        else:
            self._set_library_status("NO MISSING METADATA FOUND")

    def save_current_track_to_library_playlist(self: "OpenAudioApp") -> None:
        track = self.current_track
        if track is None:
            self._set_library_status("NOTHING IS PLAYING", error=True)
            return
        library = self._get_library()
        try:
            path = (
                self.current_track_path
                if self.current_track_path and self.current_track_path.is_file()
                else None
            )
            track_id = library.add_track(track, path)
            playlist_id = library.create_playlist("Favorites")
            library.add_to_playlist(playlist_id, track_id)
            library.set_favorite(track_id, True)
        except Exception as exc:
            self._set_library_status(f"COULD NOT SAVE TRACK: {exc}", error=True)
            return
        self.current_library_id = track_id
        self._set_library_status("SAVED TO FAVORITES")
