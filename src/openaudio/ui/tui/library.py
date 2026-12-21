"""Local library actions and metadata repair workflows."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

from textual import work
from textual.widgets import Button, DataTable, Input, Label, Select

from openaudio.core.library import (
    LibraryItem,
    MetadataRepairResult,
    MusicLibrary,
    ScanResult,
)
from openaudio.utils.formatting import format_duration

from .queue import QueueEntry
from .widgets import PlaylistNameDialog

if TYPE_CHECKING:
    from .app import OpenAudioApp

LIBRARY_TABS = ("songs", "playlists", "artists")
LIKED_PLAYLIST_KEY = "liked"


class LibraryTabMixin:
    # ------------------------------------------------------------------
    # Library sub-tabs and shared helpers
    # ------------------------------------------------------------------
    def switch_library_tab(self: "OpenAudioApp", tab_name: str) -> None:
        if tab_name not in LIBRARY_TABS:
            return
        self.active_library_tab = tab_name
        for name in LIBRARY_TABS:
            panel = self.query_one(f"#library-{name}-panel")
            button = self.query_one(f"#lib-tab-{name}", Button)
            if name == tab_name:
                panel.remove_class("hidden")
                button.remove_class("lib-subtab")
                button.add_class("lib-subtab-active")
            else:
                panel.add_class("hidden")
                button.remove_class("lib-subtab-active")
                button.add_class("lib-subtab")
        self._refresh_library_active_subtab()

    def toggle_library_playlists(self: "OpenAudioApp") -> None:
        # Kept as a compatibility shim for callers of the old toggle button.
        self.switch_library_tab("playlists")

    def _refresh_library_active_subtab(
        self: "OpenAudioApp", query: Optional[str] = None
    ) -> None:
        if query is None:
            query = self.query_one("#library-search-input", Input).value
        query = query.strip()
        if self.active_library_tab == "playlists":
            self._refresh_library_playlists()
        elif self.active_library_tab == "artists":
            self._refresh_library_artists(query)

    def _playlist_key(self, playlist_id: int) -> str:
        return f"id:{playlist_id}"

    @staticmethod
    def _entry_from_library_item(item: LibraryItem) -> QueueEntry:
        path = item.path if item.path is not None and item.path.is_file() else None
        return QueueEntry(
            track=item.metadata,
            path=path,
            library_id=item.id,
        )

    def _entries_from_library_items(
        self: "OpenAudioApp", items: List[LibraryItem]
    ) -> List[QueueEntry]:
        return [self._entry_from_library_item(item) for item in items]

    # ------------------------------------------------------------------
    # Songs sub-tab
    # ------------------------------------------------------------------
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
            items = library.list_tracks(query, limit=None)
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
                "♥" if item.favorite else "",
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
        # Keep the other sub-tabs in sync without stealing focus.
        self._refresh_library_playlists()
        self._refresh_library_artists(query.strip())

    def _set_library_status(
        self: "OpenAudioApp", message: str, *, error: bool = False
    ) -> None:
        label = self.query_one("#library-status", Label)
        label.update(message)
        label.set_class(error, "library-status-error")

    def _selected_library_item(
        self: "OpenAudioApp",
    ) -> LibraryItem | None:
        table = self.query_one("#library-table", DataTable)
        row = table.cursor_row
        if row is None or not 0 <= row < len(self.library_items_cache):
            self._set_library_status("SELECT A TRACK FIRST", error=True)
            return None
        return self.library_items_cache[row]

    def _play_library_item(
        self: "OpenAudioApp", item: LibraryItem
    ) -> None:
        self.action_switch_tab("stream")
        items = self.library_items_cache
        start_index = next(
            (index for index, entry in enumerate(items) if entry.id == item.id),
            -1,
        )
        if start_index < 0:
            items = [item]
            start_index = 0
        entries = self._entries_from_library_items(items)
        self.play_entries(entries, start_index, "Library · Songs")

    def play_selected_library_track(self: "OpenAudioApp") -> None:
        item = self._selected_library_item()
        if item is None:
            return
        self._play_library_item(item)

    def queue_selected_library_track(self: "OpenAudioApp") -> None:
        item = self._selected_library_item()
        if item is None:
            return
        self.enqueue_entries(
            [self._entry_from_library_item(item)], source_label="Library"
        )
        self._set_library_status(f"ADDED TO QUEUE: {item.metadata.title.upper()}")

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
            "REMOVED FROM LIKED SONGS" if item.favorite else "SAVED TO LIKED SONGS"
        )

    # ------------------------------------------------------------------
    # Playlists sub-tab
    # ------------------------------------------------------------------
    def _refresh_library_playlists(
        self: "OpenAudioApp", query: Optional[str] = None
    ) -> None:
        try:
            table = self.query_one("#library-playlists-table", DataTable)
            library = self._get_library()
            liked_items = library.list_tracks(favorites_only=True, limit=None)
            playlists = library.list_playlists()
        except Exception as exc:
            self._set_library_status(f"LIBRARY ERROR: {exc}", error=True)
            return

        if query is None:
            try:
                query = self.query_one("#library-playlist-search", Input).value
            except Exception:
                query = ""
        query_folded = query.strip().casefold()
        playlist_data: List[Tuple[str, Optional[int], str, List[LibraryItem]]] = [
            (LIKED_PLAYLIST_KEY, None, "Liked Songs", liked_items)
        ]
        for playlist in playlists:
            items = library.playlist_tracks(playlist.id)
            playlist_data.append(
                (
                    self._playlist_key(playlist.id),
                    playlist.id,
                    playlist.name,
                    items,
                )
            )

        visible_keys = [key for key, _pid, _name, _items in playlist_data]
        if self.selected_playlist_key not in visible_keys:
            self.selected_playlist_key = LIKED_PLAYLIST_KEY

        table.clear()
        rows: List[dict] = []
        cache: Dict[str, List[LibraryItem]] = {}
        for key, playlist_id, name, items in playlist_data:
            cache[key] = items
            if query_folded and query_folded not in name.casefold():
                continue
            expanded = key in self.expanded_playlists
            rows.append(
                {
                    "kind": "playlist",
                    "key": key,
                    "playlist_id": playlist_id,
                    "name": name,
                }
            )
            track_word = "TRACK" if len(items) == 1 else "TRACKS"
            table.add_row(
                "-" if expanded else "+",
                name,
                f"{len(items)} {track_word}",
                "",
                key=f"row:{len(rows) - 1}",
            )
            if expanded:
                for index, item in enumerate(items, 1):
                    metadata = item.metadata
                    rows.append(
                        {
                            "kind": "track",
                            "key": key,
                            "playlist_id": playlist_id,
                            "name": name,
                            "track": item,
                            "index": index - 1,
                        }
                    )
                    table.add_row(
                        "›",
                        f"  {metadata.title}",
                        metadata.artist_str,
                        format_duration(metadata.duration_seconds)
                        if metadata.duration_seconds
                        else "--:--",
                        key=f"row:{len(rows) - 1}",
                    )
        self.library_playlist_rows_cache = rows
        self.library_playlist_tracks_cache = cache
        if self.selected_playlist_key not in cache:
            self.selected_playlist_key = LIKED_PLAYLIST_KEY

    def _selected_playlist_key(self: "OpenAudioApp") -> str:
        table = self.query_one("#library-playlists-table", DataTable)
        row = table.cursor_row
        if row is not None and 0 <= row < len(self.library_playlist_rows_cache):
            return str(self.library_playlist_rows_cache[row]["key"])
        return self.selected_playlist_key

    def _playlist_name_for_key(self: "OpenAudioApp", key: str) -> str:
        if key == LIKED_PLAYLIST_KEY:
            return "Liked Songs"
        if key.startswith("id:"):
            try:
                playlist_id = int(key.split(":", 1)[1])
            except ValueError:
                return "Playlist"
            for playlist in self._get_library().list_playlists():
                if playlist.id == playlist_id:
                    return playlist.name
        return "Playlist"

    def _playlist_tracks_for_key(
        self: "OpenAudioApp", key: str
    ) -> List[LibraryItem]:
        if key in self.library_playlist_tracks_cache:
            return self.library_playlist_tracks_cache[key]
        library = self._get_library()
        if key == LIKED_PLAYLIST_KEY:
            return library.list_tracks(favorites_only=True, limit=None)
        if key.startswith("id:"):
            try:
                return library.playlist_tracks(int(key.split(":", 1)[1]))
            except ValueError:
                return []
        return []

    def toggle_selected_playlist(self: "OpenAudioApp") -> None:
        self.toggle_playlist_expansion(self._selected_playlist_key())

    def toggle_playlist_expansion(self: "OpenAudioApp", key: str) -> None:
        if key in self.expanded_playlists:
            self.expanded_playlists.remove(key)
            self._set_library_status(
                f"COLLAPSED: {self._playlist_name_for_key(key).upper()}"
            )
        else:
            self.expanded_playlists.add(key)
            self._set_library_status(
                f"EXPANDED: {self._playlist_name_for_key(key).upper()}"
            )
        self.selected_playlist_key = key
        self._refresh_library_playlists()

    def create_library_playlist(self: "OpenAudioApp") -> None:
        self.push_screen(
            PlaylistNameDialog(
                title="Name of the Playlist",
                confirm_label="Create",
            ),
            self._on_playlist_name_created,
        )

    def _on_playlist_name_created(
        self: "OpenAudioApp", name: Optional[str]
    ) -> None:
        if not name:
            return
        clean_name = name.strip()
        if not clean_name:
            self._set_library_status("ENTER A PLAYLIST NAME FIRST", error=True)
            return
        try:
            playlist_id = self._get_library().create_playlist(clean_name)
        except Exception as exc:
            self._set_library_status(f"COULD NOT CREATE PLAYLIST: {exc}", error=True)
            return
        try:
            self.query_one("#library-playlist-search", Input).value = ""
        except Exception:
            pass
        self.refresh_library_table()
        self.query_one("#library-playlist-select", Select).value = playlist_id
        self.selected_playlist_key = self._playlist_key(playlist_id)
        self._refresh_library_playlists()
        self._set_library_status(f"CREATED PLAYLIST: {clean_name.upper()}")

    def add_selected_to_playlist(self: "OpenAudioApp") -> None:
        item = self._selected_library_item()
        if item is None:
            return
        selected_playlist = self.query_one("#library-playlist-select", Select).value
        if selected_playlist is Select.NULL or not isinstance(
            selected_playlist, (int, str)
        ):
            self._set_library_status("SELECT A PLAYLIST FIRST", error=True)
            return
        try:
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
                self._set_library_status(
                    "SELECTED PLAYLIST NO LONGER EXISTS", error=True
                )
                return
            added = self._get_library().add_to_playlist(playlist_id, item.id)
        except Exception as exc:
            self._set_library_status(f"COULD NOT SAVE PLAYLIST: {exc}", error=True)
            return
        self.refresh_library_table()
        self._set_library_status(
            f"ADDED TO {playlist.name.upper()}"
            if added
            else f"ALREADY IN {playlist.name.upper()}"
        )

    def play_selected_playlist(self: "OpenAudioApp") -> None:
        key = self._selected_playlist_key()
        items = self._playlist_tracks_for_key(key)
        if not items:
            self._set_library_status("PLAYLIST IS EMPTY", error=True)
            return
        name = self._playlist_name_for_key(key)
        self.selected_playlist_key = key
        self.action_switch_tab("stream")
        self.play_entries(
            self._entries_from_library_items(items),
            0,
            f"Playlist · {name}",
        )

    def queue_selected_playlist(self: "OpenAudioApp") -> None:
        key = self._selected_playlist_key()
        items = self._playlist_tracks_for_key(key)
        if not items:
            self._set_library_status("PLAYLIST IS EMPTY", error=True)
            return
        name = self._playlist_name_for_key(key)
        count = self.enqueue_entries(
            self._entries_from_library_items(items),
            source_label=f"Playlist · {name}",
        )
        noun = "TRACK" if count == 1 else "TRACKS"
        self._set_library_status(f"ADDED {count} {noun} FROM {name.upper()} TO QUEUE")

    def rename_selected_playlist(self: "OpenAudioApp") -> None:
        key = self._selected_playlist_key()
        if key == LIKED_PLAYLIST_KEY:
            self._set_library_status(
                "LIKED SONGS CANNOT BE RENAMED", error=True
            )
            return
        if not key.startswith("id:"):
            return
        current_name = self._playlist_name_for_key(key)
        self.push_screen(
            PlaylistNameDialog(
                title="Rename Playlist",
                initial=current_name,
                confirm_label="Rename",
            ),
            lambda name: self._on_playlist_name_renamed(key, name),
        )

    def _on_playlist_name_renamed(
        self: "OpenAudioApp", key: str, name: Optional[str]
    ) -> None:
        if not name:
            return
        clean_name = name.strip()
        if not clean_name:
            self._set_library_status(
                "ENTER A NEW PLAYLIST NAME FIRST", error=True
            )
            return
        try:
            playlist_id = int(key.split(":", 1)[1])
            self._get_library().rename_playlist(playlist_id, clean_name)
        except Exception as exc:
            self._set_library_status(f"COULD NOT RENAME PLAYLIST: {exc}", error=True)
            return
        self.refresh_library_table()
        self._set_library_status(f"RENAMED PLAYLIST TO: {clean_name.upper()}")

    def delete_selected_playlist(self: "OpenAudioApp") -> None:
        key = self._selected_playlist_key()
        if key == LIKED_PLAYLIST_KEY:
            self._set_library_status(
                "LIKED SONGS CANNOT BE DELETED", error=True
            )
            return
        if not key.startswith("id:"):
            return
        name = self._playlist_name_for_key(key)
        try:
            playlist_id = int(key.split(":", 1)[1])
            self._get_library().delete_playlist(playlist_id)
        except Exception as exc:
            self._set_library_status(f"COULD NOT DELETE PLAYLIST: {exc}", error=True)
            return
        self.expanded_playlists.discard(key)
        if self.selected_playlist_key == key:
            self.selected_playlist_key = LIKED_PLAYLIST_KEY
        self.refresh_library_table()
        self._set_library_status(f"DELETED PLAYLIST: {name.upper()}")

    def remove_selected_playlist_track(self: "OpenAudioApp") -> None:
        selection = self.selected_playlist_track
        if selection is None:
            self._set_library_status(
                "SELECT A PLAYLIST TRACK FIRST", error=True
            )
            return
        key, item = selection
        try:
            if key == LIKED_PLAYLIST_KEY:
                self._get_library().set_favorite(item.id, False)
                message = f"REMOVED FROM LIKED SONGS: {item.metadata.title.upper()}"
            elif key.startswith("id:"):
                playlist_id = int(key.split(":", 1)[1])
                if not self._get_library().remove_from_playlist(playlist_id, item.id):
                    self._set_library_status(
                        "TRACK IS NO LONGER IN THAT PLAYLIST", error=True
                    )
                    return
                name = self._playlist_name_for_key(key)
                message = f"REMOVED FROM {name.upper()}: {item.metadata.title.upper()}"
            else:
                return
        except Exception as exc:
            self._set_library_status(f"COULD NOT REMOVE TRACK: {exc}", error=True)
            return
        self.selected_playlist_track = None
        self.refresh_library_table()
        self._set_library_status(message)

    def _handle_playlist_row_selected(
        self: "OpenAudioApp", row: int
    ) -> None:
        if not 0 <= row < len(self.library_playlist_rows_cache):
            return
        entry = self.library_playlist_rows_cache[row]
        key = str(entry["key"])
        self.selected_playlist_key = key
        if entry["kind"] == "playlist":
            self.toggle_playlist_expansion(key)
            return
        item = entry.get("track")
        if not isinstance(item, LibraryItem):
            return
        self.selected_playlist_track = (key, item)
        items = self._playlist_tracks_for_key(key)
        start_index = next(
            (index for index, track in enumerate(items) if track.id == item.id),
            -1,
        )
        if start_index < 0:
            return
        self.action_switch_tab("stream")
        self.play_entries(
            self._entries_from_library_items(items),
            start_index,
            f"Playlist · {self._playlist_name_for_key(key)}",
        )

    # ------------------------------------------------------------------
    # Artists sub-tab
    # ------------------------------------------------------------------
    def _refresh_library_artists(
        self: "OpenAudioApp", query: str = ""
    ) -> None:
        try:
            table = self.query_one("#library-artists-table", DataTable)
            artists = self._get_library().list_artists()
        except Exception as exc:
            self._set_library_status(f"LIBRARY ERROR: {exc}", error=True)
            return
        query_folded = query.strip().casefold()
        visible = [
            artist
            for artist in artists
            if not query_folded or query_folded in artist.name.casefold()
        ]
        self.library_artist_cache = [
            (artist.name, artist.track_count, artist.album_count)
            for artist in visible
        ]
        table.clear()
        for index, (name, track_count, album_count) in enumerate(
            self.library_artist_cache
        ):
            table.add_row(
                name,
                str(track_count),
                str(album_count),
                key=f"artist:{index}",
            )
        names = [name for name, _tracks, _albums in self.library_artist_cache]
        if self.library_selected_artist not in names:
            self.library_selected_artist = names[0] if names else None
        self._show_artist_tracks(self.library_selected_artist)

    def _show_artist_tracks(
        self: "OpenAudioApp", artist_name: Optional[str]
    ) -> None:
        table = self.query_one("#library-artist-tracks-table", DataTable)
        table.clear()
        self.library_artist_tracks_cache = []
        if not artist_name:
            return
        try:
            items = self._get_library().tracks_for_artist(artist_name)
        except Exception as exc:
            self._set_library_status(f"LIBRARY ERROR: {exc}", error=True)
            return
        self.library_artist_tracks_cache = items
        for index, item in enumerate(items, 1):
            metadata = item.metadata
            table.add_row(
                str(index),
                metadata.title,
                metadata.album,
                format_duration(metadata.duration_seconds)
                if metadata.duration_seconds
                else "--:--",
                key=str(item.id),
            )

    def _handle_artist_row_highlighted(
        self: "OpenAudioApp", row: int
    ) -> None:
        if not 0 <= row < len(self.library_artist_cache):
            return
        name = self.library_artist_cache[row][0]
        if name == self.library_selected_artist:
            if self.library_artist_tracks_cache:
                return
        self.library_selected_artist = name
        self._show_artist_tracks(name)

    def play_selected_artist(self: "OpenAudioApp") -> None:
        name = self.library_selected_artist
        if not name:
            self._set_library_status("SELECT AN ARTIST FIRST", error=True)
            return
        items = self.library_artist_tracks_cache
        if not items:
            items = self._get_library().tracks_for_artist(name)
            self.library_artist_tracks_cache = items
        if not items:
            self._set_library_status("ARTIST HAS NO TRACKS", error=True)
            return
        self.action_switch_tab("stream")
        self.play_entries(
            self._entries_from_library_items(items),
            0,
            f"Artist · {name}",
        )

    def queue_selected_artist(self: "OpenAudioApp") -> None:
        name = self.library_selected_artist
        if not name:
            self._set_library_status("SELECT AN ARTIST FIRST", error=True)
            return
        items = self.library_artist_tracks_cache
        if not items:
            items = self._get_library().tracks_for_artist(name)
            self.library_artist_tracks_cache = items
        if not items:
            self._set_library_status("ARTIST HAS NO TRACKS", error=True)
            return
        count = self.enqueue_entries(
            self._entries_from_library_items(items),
            source_label=f"Artist · {name}",
        )
        noun = "TRACK" if count == 1 else "TRACKS"
        self._set_library_status(f"ADDED {count} {noun} TO QUEUE FROM {name.upper()}")

    def play_selected_artist_track(self: "OpenAudioApp") -> None:
        table = self.query_one("#library-artist-tracks-table", DataTable)
        row = table.cursor_row
        items = self.library_artist_tracks_cache
        if row is None or not 0 <= row < len(items):
            self._set_library_status("SELECT AN ARTIST TRACK FIRST", error=True)
            return
        name = self.library_selected_artist or "Artist"
        self.action_switch_tab("stream")
        self.play_entries(
            self._entries_from_library_items(items),
            row,
            f"Artist · {name}",
        )

    def _handle_artist_track_row_selected(
        self: "OpenAudioApp", row: int
    ) -> None:
        table = self.query_one("#library-artist-tracks-table", DataTable)
        table.move_cursor(row=row)
        self.play_selected_artist_track()

    def _handle_artist_row_selected(self: "OpenAudioApp", row: int) -> None:
        self._handle_artist_row_highlighted(row)
        if 0 <= row < len(self.library_artist_cache):
            self.library_selected_artist = self.library_artist_cache[row][0]
            self._show_artist_tracks(self.library_selected_artist)

    # ------------------------------------------------------------------
    # Playlist track selection helper (called from table events)
    # ------------------------------------------------------------------
    def _handle_playlist_row_highlighted(
        self: "OpenAudioApp", row: int
    ) -> None:
        if not 0 <= row < len(self.library_playlist_rows_cache):
            return
        entry = self.library_playlist_rows_cache[row]
        key = str(entry["key"])
        self.selected_playlist_key = key
        if entry["kind"] == "track":
            item = entry.get("track")
            if isinstance(item, LibraryItem):
                self.selected_playlist_track = (key, item)
        else:
            self.selected_playlist_track = None

    # ------------------------------------------------------------------
    # Scan, repair and legacy save helper
    # ------------------------------------------------------------------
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
            library.set_favorite(track_id, True)
        except Exception as exc:
            self._set_library_status(f"COULD NOT SAVE TRACK: {exc}", error=True)
            return
        self.current_library_id = track_id
        self.refresh_library_table()
        self._set_library_status("SAVED TO LIKED SONGS")
