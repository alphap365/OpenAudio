"""Stream tab: playback, synced lyrics, and cover art."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, List, Optional, Tuple

from bisect import bisect_right
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from PIL import Image as PILImage
from rich.text import Text
from textual import work
from textual.containers import VerticalScroll
from textual.widgets import Button, DataTable, Input, Label

from openaudio.core.lyrics import LyricsFetcher
from openaudio.core.models import TrackMetadata, is_missing_album
from openaudio.core.pipeline import DownloadPipeline
from openaudio.core.romanize import romanize_text
from openaudio.core.streaming import AudioStreamer, VLCStreamSession
from openaudio.utils.formatting import format_duration

from .artwork import (
    CoverArtError,
    decode_cover,
    extract_embedded_cover,
    fetch_cover_bytes,
    placeholder_cover,
)
from .queue import QueueEntry
from .widgets import AlbumArt, LyricLine, SeekBar

if TYPE_CHECKING:
    from .app import OpenAudioApp

logger = logging.getLogger(__name__)


class StreamTabMixin:
    def _set_stream_status(self: "OpenAudioApp", message: str, tone: str = "idle") -> None:
        label = self.query_one("#stream-status", Label)
        for candidate in ("idle", "busy", "ok", "error"):
            label.remove_class(f"stream-status-{candidate}")
        label.add_class(f"stream-status-{tone}")
        label.update(message)

    def _set_stream_play_pause_button(
        self: "OpenAudioApp", label: str, *, disabled: bool
    ) -> None:
        button = self.query_one("#btn-stream-play-pause", Button)
        button.label = label
        button.disabled = disabled

    def _set_stream_stop_button(
        self: "OpenAudioApp", label: str, *, visible: bool
    ) -> None:
        button = self.query_one("#btn-stream-stop", Button)
        button.label = label
        button.disabled = not visible
        button.set_class(not visible, "hidden")

    def _reset_stream_visuals(self: "OpenAudioApp") -> None:
        self._reset_stream_artwork()
        self._reset_stream_lyrics()
        self.query_one("#stream-time-label", Label).update("00:00 / 00:00")
        seek_bar = self.query_one("#stream-seek-bar", SeekBar)
        seek_bar.update_playback(0, 0)
        seek_bar.disabled = True

    @staticmethod
    def _parse_local_file_input(query: str) -> Optional[Path]:
        if not query.lower().startswith("file://"):
            return None
        parsed = urlparse(query)
        if parsed.scheme.lower() != "file":
            return None
        raw_path = url2pathname(unquote(parsed.path))
        if parsed.netloc and parsed.netloc.lower() not in ("", "localhost"):
            raw_path = f"//{parsed.netloc}{raw_path}"
        if not raw_path:
            return None
        return Path(raw_path)

    def _local_track_metadata(self: "OpenAudioApp", path: Path) -> TrackMetadata:
        try:
            item = self._get_library().find_track_by_path(path)
            if item is not None:
                return item.metadata
        except Exception:
            pass
        try:
            from openaudio.core.library import _read_local_metadata

            metadata, _, _ = _read_local_metadata(path)
            return metadata
        except Exception:
            return TrackMetadata(
                title=path.stem or path.name,
                source_provider="local",
            )

    def _start_local_input(self: "OpenAudioApp", path: Path) -> None:
        if not path.is_file():
            self._set_stream_status(f"LOCAL AUDIO FILE NOT FOUND: {path}", "error")
            return
        track = self._local_track_metadata(path)
        preserve_queue = self._stream_from_queue
        self._stream_from_queue = False
        if not preserve_queue:
            self.playback_queue.set_entries(
                [QueueEntry(track=track, path=path)],
                0,
                "Local file",
            )
            self._refresh_stream_queue_ui()
        self.start_local_stream(path, track)

    def start_stream(self: "OpenAudioApp", track: Optional[TrackMetadata] = None) -> None:
        if self.is_stream_loading:
            self._set_stream_status("A track is already being prepared", "busy")
            return

        query = self.query_one("#stream-track-input", Input).value.strip()
        if not track and not query:
            self._set_stream_status("Enter a song query or track URL", "error")
            return
        if not track:
            local_path = self._parse_local_file_input(query)
            if local_path is not None:
                self._start_local_input(local_path)
                return

        preserve_queue = self._stream_from_queue
        self._stream_from_queue = False
        if self.stream_session is not None:
            self.stop_stream(update_ui=False)
        self._reset_stream_lyrics()
        self._reset_stream_artwork()

        self._stream_generation += 1
        generation = self._stream_generation
        self.is_stream_loading = True
        self._queue_failure_streak = 0
        if track is None and not preserve_queue:
            self.playback_queue.clear()
            self._refresh_stream_queue_ui()
        self._set_stream_status("RESOLVING TRACK AND STARTING PLAYER...", "busy")
        self._set_stream_play_pause_button("PLAY", disabled=True)
        self._set_stream_stop_button("CANCEL", visible=True)
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
        self._refresh_stream_queue_ui()
        self.run_stream_worker(query, generation, track, preserve_queue)

    def start_local_stream(
        self: "OpenAudioApp", path: Path, track: TrackMetadata
    ) -> None:
        if self.is_stream_loading:
            self._set_stream_status("A track is already being prepared", "busy")
            return
        if not path.is_file():
            self._set_stream_status(f"Local audio file not found: {path}", "error")
            return
        if self.stream_session is not None:
            self.stop_stream(update_ui=False)
        self._reset_stream_lyrics()
        self._reset_stream_artwork()
        self._stream_generation += 1
        generation = self._stream_generation
        self.is_stream_loading = True
        self.query_one("#stream-track-input", Input).value = str(path)
        self._set_stream_status("OPENING LOCAL TRACK...", "busy")
        self._set_stream_play_pause_button("PLAY", disabled=True)
        self._set_stream_stop_button("CANCEL", visible=True)
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
        self._refresh_stream_queue_ui()
        self.run_local_stream_worker(path, track, generation)

    @work(thread=True)
    def run_local_stream_worker(
        self: "OpenAudioApp", path: Path, track: TrackMetadata, generation: int
    ) -> None:
        session: Optional[VLCStreamSession] = None
        try:
            session = AudioStreamer.open_local_session(path)
            session.play()
            session.wait_until_playing()
            if generation != self._stream_generation:
                self._close_stream_session(session)
                return
            if not self._call_ui(
                self._on_stream_ready, session, track, generation, path
            ):
                self._close_stream_session(session)
                return
            session = None
        except Exception as exc:
            self._close_stream_session(session)
            self._call_ui(self._on_stream_error, str(exc), generation)

    @work(thread=True)
    def run_stream_worker(
        self: "OpenAudioApp",
        query: str,
        generation: int,
        track: Optional[TrackMetadata] = None,
        preserve_queue: bool = False,
    ) -> None:
        session: Optional[VLCStreamSession] = None
        try:
            queue_tracks: Optional[List[TrackMetadata]] = None
            queue_source = "Direct input"
            if track is None:
                playlist = DownloadPipeline.resolve_input(
                    query,
                    spotify_client_id=self.config.get("spotify_client_id", ""),
                    spotify_client_secret=self.config.get("spotify_client_secret", ""),
                    search_source=self.active_search_source,
                )
                if not playlist.tracks:
                    raise RuntimeError("No playable tracks were found for that input.")
                queue_tracks = list(playlist.tracks)
                queue_source = (
                    f"Direct input · {playlist.title}"
                    if playlist.title
                    else "Direct input"
                )
                track = queue_tracks[0]
                if preserve_queue:
                    queue_tracks = None

            session = AudioStreamer.open_session(track)
            session.play()
            session.wait_until_playing()
            if generation != self._stream_generation:
                self._close_stream_session(session)
                return

            if not self._call_ui(
                self._on_stream_ready,
                session,
                track,
                generation,
                None,
                queue_tracks,
                queue_source,
            ):
                self._close_stream_session(session)
                return
            session = None
        except Exception as exc:
            self._close_stream_session(session)
            self._call_ui(self._on_stream_error, str(exc), generation)

    def _on_stream_ready(
        self: "OpenAudioApp",
        session: VLCStreamSession,
        track: TrackMetadata,
        generation: int,
        path: Path | None = None,
        queue_tracks: Optional[List[TrackMetadata]] = None,
        queue_source: str = "Direct input",
    ) -> None:
        if generation != self._stream_generation:
            self._close_stream_session(session)
            return

        self.stream_session = session
        self.is_stream_loading = False
        self._queue_failure_streak = 0
        self._remember_current_track(track, path)
        if queue_tracks is not None:
            self.playback_queue.set_entries(
                [QueueEntry(track=item) for item in queue_tracks],
                0,
                queue_source,
            )
        elif self.playback_queue.current is None:
            self.playback_queue.set_entries(
                [QueueEntry(track=track, path=path)],
                0,
                "Direct input",
            )
        self.query_one("#stream-header", Label).update("NOW PLAYING")
        album = "" if is_missing_album(track.album) else str(track.album).strip()
        provider = str(track.source_provider or "").strip()
        meta = " · ".join(
            part
            for part in (
                album,
                track.release_year,
                provider.upper() if provider.lower() != "unknown" else "",
            )
            if part
        )
        self._set_stream_meta_label(
            "#stream-track-label", track.title or "Unknown title"
        )
        self._set_stream_meta_label("#stream-artist-label", track.artist_str)
        self._set_stream_meta_label("#stream-album-label", meta)
        self._set_stream_play_pause_button("PAUSE", disabled=False)
        self._set_stream_stop_button("STOP", visible=True)
        seek_bar = self.query_one("#stream-seek-bar", SeekBar)
        seek_bar.disabled = False
        self._set_stream_status("PLAYING", "ok")
        self._refresh_stream_progress()
        seek_bar.focus()
        self._stream_timer = self.set_interval(
            0.5, self._refresh_stream_progress
        )
        columns, rows = self._stream_artwork_size()
        self.load_stream_artwork(track, generation, columns, rows, path)
        if self.fetch_lyrics:
            self.load_stream_lyrics(track, generation)
        self._refresh_stream_queue_ui()

    def _stream_artwork_size(self: "OpenAudioApp") -> Tuple[int, int]:
        width = self.size.width or 80
        height = self.size.height or 24
        if width < 60 or height < 28:
            return 18, 9
        if width < 90 or height < 36:
            return 24, 12
        if width >= 130 and height >= 46:
            return 36, 18
        return 30, 15

    @work(thread=True, group="stream-art", exclusive=True)
    def load_stream_artwork(
        self: "OpenAudioApp",
        track: TrackMetadata,
        generation: int,
        columns: int,
        rows: int,
        path: Path | None = None,
    ) -> None:
        url = (track.cover_url or "").strip()
        cache_key = f"local:{path}:{url}" if path else url
        rendered = self._stream_art_cache.get(cache_key)
        if rendered is None:
            if path:
                try:
                    cover = extract_embedded_cover(path)
                    if cover:
                        rendered = decode_cover(cover)
                except CoverArtError as exc:
                    logger.warning("Could not load embedded cover art: %s", exc)
            if rendered is None and url:
                try:
                    rendered = decode_cover(fetch_cover_bytes(url))
                except CoverArtError as exc:
                    logger.warning("Could not load cover art: %s", exc)
            if rendered is None:
                rendered = placeholder_cover()
            self._stream_art_cache[cache_key] = rendered
        self._call_ui(
            self._on_stream_artwork_ready, rendered, generation, columns, rows
        )

    def _on_stream_artwork_ready(
        self: "OpenAudioApp",
        art: PILImage.Image,
        generation: int,
        columns: int,
        rows: int,
    ) -> None:
        if generation != self._stream_generation:
            return
        widget = self.query_one("#stream-art", AlbumArt)
        widget.styles.width = columns
        widget.styles.height = rows
        widget.image = art
        widget.remove_class("hidden")

    def _set_stream_meta_label(self: "OpenAudioApp", selector: str, text: str) -> None:
        label = self.query_one(selector, Label)
        label.update(Text(text))
        if text:
            label.remove_class("hidden")
        else:
            label.add_class("hidden")

    def _reset_stream_artwork(self: "OpenAudioApp") -> None:
        widget = self.query_one("#stream-art", AlbumArt)
        widget.image = None
        widget.styles.width = "auto"
        widget.styles.height = "auto"
        widget.add_class("hidden")
        self.query_one("#stream-header", Label).update("STREAM")
        self._set_stream_meta_label("#stream-track-label", "")
        self._set_stream_meta_label("#stream-artist-label", "")
        self._set_stream_meta_label("#stream-album-label", "")

    @work(thread=True, group="stream-lyrics", exclusive=True)
    def load_stream_lyrics(self: "OpenAudioApp", track: TrackMetadata, generation: int) -> None:
        try:
            plain_lyrics, synced_lyrics = LyricsFetcher.fetch_lyrics(track)
            lines = LyricsFetcher.parse_lrc(synced_lyrics)
        except Exception:
            plain_lyrics, lines = None, []
        self._call_ui(
            self._on_stream_lyrics_ready, lines, plain_lyrics, generation
        )

    def _on_stream_lyrics_ready(
        self: "OpenAudioApp",
        lines: List[Tuple[float, str]],
        plain_lyrics: Optional[str],
        generation: int,
    ) -> None:
        if generation != self._stream_generation:
            return

        preview = self.query_one("#stream-lyrics-preview", Label)
        toggle = self.query_one("#btn-stream-lyrics-toggle", Button)
        full = self.query_one("#stream-lyrics-full", VerticalScroll)

        if not lines:
            preview.update(
                Text(
                    "NO SYNCED LYRICS AVAILABLE"
                    if not plain_lyrics
                    else "LYRICS AVAILABLE BUT NOT TIME-SYNCED",
                    style="dim #666666",
                    justify="center",
                )
            )
            preview.remove_class("hidden")
            toggle.add_class("hidden")
            full.add_class("hidden")
            self.call_after_refresh(self._reveal_lyrics_preview)
            return

        self._stream_lyrics = lines
        self._stream_lyric_times = [timestamp for timestamp, _ in lines]
        self._stream_lyric_index = -1
        self._stream_lyric_widgets = []
        self._stream_lyrics_expanded = False
        preview.remove_class("hidden")
        toggle.remove_class("hidden")
        toggle.label = "SHOW FULL LYRICS"
        full.add_class("hidden")
        self.call_after_refresh(self._reveal_lyrics_preview)
        self.run_worker(
            self._apply_stream_lyrics(lines, generation),
            group="stream-lyrics-view",
            exclusive=True,
        )
        self._refresh_stream_lyrics(force=True)

    async def _apply_stream_lyrics(
        self: "OpenAudioApp", lines: List[Tuple[float, str]], generation: int
    ) -> None:
        full = self.query_one("#stream-lyrics-full", VerticalScroll)
        await full.remove_children()
        if generation != self._stream_generation or lines is not self._stream_lyrics:
            return

        widgets = [
            LyricLine(
                self._display_lyric_text(text) or " ",
                timestamp,
                classes="lyric-line",
            )
            for timestamp, text in lines
        ]
        await full.mount_all(widgets)
        if generation != self._stream_generation or lines is not self._stream_lyrics:
            return
        self._stream_lyric_widgets = widgets
        if 0 <= self._stream_lyric_index < len(widgets):
            widgets[self._stream_lyric_index].add_class("lyric-line-active")
        if self._stream_lyrics_expanded:
            self._scroll_full_lyrics_to_current(force=True)

    def _display_lyric_text(self: "OpenAudioApp", text: str) -> str:
        if self.romanize_lyrics:
            return romanize_text(text)
        return text

    def _refresh_stream_lyric_text(self: "OpenAudioApp") -> None:
        widgets = self._stream_lyric_widgets
        for widget, (_, text) in zip(widgets, self._stream_lyrics):
            widget.update(self._display_lyric_text(text) or " ")
        self._refresh_stream_lyrics(force=True)

    def _refresh_stream_lyrics(
        self: "OpenAudioApp", current_seconds: Optional[float] = None, force: bool = False
    ) -> None:
        lines = self._stream_lyrics
        if not lines:
            return

        if current_seconds is None:
            session = self.stream_session
            current_seconds = (
                session.current_time_ms / 1000 if session is not None else 0.0
            )

        index = bisect_right(self._stream_lyric_times, current_seconds) - 1
        index = max(0, min(index, len(lines) - 1))
        if index == self._stream_lyric_index and not force:
            return

        previous_index = self._stream_lyric_index
        self._stream_lyric_index = index

        previous_text = (
            self._display_lyric_text(lines[index - 1][1]) if index > 0 else ""
        )
        current_text = self._display_lyric_text(lines[index][1])
        next_text = (
            self._display_lyric_text(lines[index + 1][1])
            if index + 1 < len(lines)
            else ""
        )
        preview = Text(justify="center")
        preview.append(previous_text, style="dim #5c5c5c")
        preview.append("\n")
        preview.append(current_text, style="bold #ffffff")
        preview.append("\n")
        preview.append(next_text, style="dim #5c5c5c")
        try:
            self.query_one("#stream-lyrics-preview", Label).update(preview)
        except Exception:
            return

        widgets = self._stream_lyric_widgets
        if widgets:
            if 0 <= previous_index < len(widgets):
                widgets[previous_index].remove_class("lyric-line-active")
            if 0 <= index < len(widgets):
                widgets[index].add_class("lyric-line-active")
            self._scroll_full_lyrics_to_current()

    def _scroll_full_lyrics_to_current(self: "OpenAudioApp", force: bool = False) -> None:
        if not self._stream_lyrics_expanded and not force:
            return
        widgets = self._stream_lyric_widgets
        index = self._stream_lyric_index
        if not (0 <= index < len(widgets)):
            return
        widget = widgets[index]
        if not widget.is_mounted:
            return
        full = self.query_one("#stream-lyrics-full", VerticalScroll)
        scroll_to_widget = getattr(full, "scroll_to_widget", None)
        if callable(scroll_to_widget):
            scroll_to_widget(widget, center=True, animate=False)
        else:
            widget.scroll_visible(animate=False)

    def _toggle_stream_lyrics_expanded(self: "OpenAudioApp") -> None:
        if not self._stream_lyrics:
            return
        self._set_stream_lyrics_expanded(not self._stream_lyrics_expanded)

    def _reveal_lyrics_preview(self: "OpenAudioApp") -> None:
        toggle = self.query_one("#btn-stream-lyrics-toggle", Button)
        if not toggle.has_class("hidden"):
            toggle.scroll_visible(animate=False)
            return
        preview = self.query_one("#stream-lyrics-preview", Label)
        if not preview.has_class("hidden"):
            preview.scroll_visible(animate=False)

    def _set_stream_lyrics_expanded(self: "OpenAudioApp", expanded: bool) -> None:
        self._stream_lyrics_expanded = expanded
        full = self.query_one("#stream-lyrics-full", VerticalScroll)
        toggle = self.query_one("#btn-stream-lyrics-toggle", Button)
        if expanded:
            full.remove_class("hidden")
            toggle.label = "HIDE FULL LYRICS"
            self.call_after_refresh(self._reveal_full_lyrics)
        else:
            full.add_class("hidden")
            toggle.label = "SHOW FULL LYRICS"
            self.call_after_refresh(self._scroll_stream_card_to_top)

    def _reveal_full_lyrics(self: "OpenAudioApp") -> None:
        self._scroll_full_lyrics_to_current(force=True)
        card = self.query_one(".stream-card")
        toggle = self.query_one("#btn-stream-lyrics-toggle", Button)
        # Anchor the sheet to the HIDE button so the toggle stays reachable and
        # the sheet gets the rest of the card instead of being pushed off-screen.
        card.scroll_to_widget(toggle, top=True, animate=False)

    def _scroll_stream_card_to_top(self: "OpenAudioApp") -> None:
        card = self.query_one(".stream-card")
        card.scroll_to(y=0, animate=False)

    def _reset_stream_lyrics(self: "OpenAudioApp") -> None:
        self._stream_lyrics = []
        self._stream_lyric_times = []
        self._stream_lyric_index = -1
        self._stream_lyric_widgets = []
        self._stream_lyrics_expanded = False

        preview = self.query_one("#stream-lyrics-preview", Label)
        preview.update("")
        preview.add_class("hidden")
        toggle = self.query_one("#btn-stream-lyrics-toggle", Button)
        toggle.label = "SHOW FULL LYRICS"
        toggle.add_class("hidden")
        full = self.query_one("#stream-lyrics-full", VerticalScroll)
        full.add_class("hidden")
        self._clear_stream_lyrics_widgets(full)
        self.call_after_refresh(self._scroll_stream_card_to_top)

    def _clear_stream_lyrics_widgets(
        self: "OpenAudioApp", full: VerticalScroll
    ) -> None:
        async def clear() -> None:
            try:
                await full.remove_children()
            except Exception:
                logger.debug("Could not clear lyric widgets", exc_info=True)

        try:
            self.run_worker(
                clear, group="stream-lyrics-view", exclusive=True
            )
        except Exception:
            logger.debug("Could not schedule lyric cleanup", exc_info=True)

    @staticmethod
    def _close_stream_session(session: Optional[VLCStreamSession]) -> None:
        if session is None:
            return
        try:
            session.close()
        except Exception:
            logger.warning("Could not close stream session", exc_info=True)

    def _detach_stream_session(self: "OpenAudioApp") -> Optional[Exception]:
        session = self.stream_session
        self.stream_session = None
        if self._stream_timer is not None:
            self._stream_timer.stop()
            self._stream_timer = None
        if session is None:
            return None
        try:
            session.close()
        except Exception as exc:
            return exc
        return None

    def _on_stream_error(self: "OpenAudioApp", message: str, generation: int) -> None:
        if generation != self._stream_generation:
            return
        self.is_stream_loading = False
        close_error = self._detach_stream_session()
        if close_error is not None:
            message = f"{message}: {close_error}"
        self._queue_failure_streak += 1
        current = self.playback_queue.index
        next_index = self.playback_queue.next_index(auto=True)
        if (
            next_index is not None
            and next_index != current
            and self._queue_failure_streak < max(1, len(self.playback_queue.entries))
        ):
            self.playback_queue.index = next_index
            self._refresh_stream_queue_ui()
            self._start_queue_entry(next_index)
            return
        self._set_stream_play_pause_button("PLAY", disabled=False)
        self._set_stream_stop_button("STOP", visible=False)
        self._reset_stream_visuals()
        self._refresh_stream_queue_ui()
        self._set_stream_status(f"ERROR: {message}", "error")

    def toggle_stream_playback(self: "OpenAudioApp") -> None:
        if self.stream_session is None:
            self.start_stream()
            return
        self.toggle_stream_pause()

    def toggle_stream_pause(self: "OpenAudioApp") -> None:
        session = self.stream_session
        if session is None:
            return

        try:
            if session.state == session.vlc.State.Paused:
                session.resume()
                self._set_stream_play_pause_button("PAUSE", disabled=False)
                self._set_stream_status("PLAYING", "ok")
            else:
                session.pause()
                self._set_stream_play_pause_button("RESUME", disabled=False)
                self._set_stream_status("PAUSED", "idle")
        except Exception as exc:
            self._set_stream_status(f"PLAYER ERROR: {exc}", "error")

    def on_seek_bar_seek_requested(self: "OpenAudioApp", event: SeekBar.SeekRequested) -> None:
        self._seek_stream_to(event.seconds)

    def on_lyric_line_seek_requested(
        self: "OpenAudioApp", event: LyricLine.SeekRequested
    ) -> None:
        self._seek_stream_to(event.seconds)

    def _seek_stream_to(self: "OpenAudioApp", seconds: float) -> None:
        session = self.stream_session
        if session is None:
            return
        try:
            session.seek_to(seconds)
            self._set_stream_status(
                f"SEEKED TO {format_duration(seconds)}", "ok"
            )
            self._refresh_stream_progress()
        except (RuntimeError, ValueError) as exc:
            self._set_stream_status(str(exc), "error")

    def stop_stream(self: "OpenAudioApp", update_ui: bool = True) -> None:
        self._stream_generation += 1
        was_loading = self.is_stream_loading
        self.is_stream_loading = False
        session = self.stream_session
        self.stream_session = None

        if self._stream_timer is not None:
            self._stream_timer.stop()
            self._stream_timer = None
        close_error = None
        if session is not None:
            try:
                session.close()
            except Exception as exc:
                close_error = exc

        if update_ui:
            self._set_stream_play_pause_button("PLAY", disabled=False)
            self._set_stream_stop_button("STOP", visible=False)
            self._reset_stream_visuals()
            self._refresh_stream_queue_ui()
            if close_error:
                self._set_stream_status(f"STOP ERROR: {close_error}", "error")
            else:
                self._set_stream_status(
                    "CANCELLED" if was_loading else "STOPPED", "idle"
                )
        elif close_error:
            # Explicit stop (update_ui=True) surfaces the problem in the status
            # bar. Teardown paths must never fail to exit because a VLC handle
            # was already invalid.
            logger.warning("Could not close stream session: %s", close_error)

    def _refresh_stream_progress(self: "OpenAudioApp") -> None:
        session = self.stream_session
        if session is None:
            return
        try:
            time_label = self.query_one("#stream-time-label", Label)
            seek_bar = self.query_one("#stream-seek-bar", SeekBar)
        except Exception:
            return

        try:
            state = session.state
        except Exception as exc:
            self._on_stream_error(f"PLAYER ERROR: {exc}", self._stream_generation)
            return
        if state == session.vlc.State.Ended:
            self._auto_advance_stream()
            return
        if state == session.vlc.State.Error:
            self._on_stream_error(
                "VLC REPORTED A PLAYBACK ERROR", self._stream_generation
            )
            return

        current_ms = session.current_time_ms
        duration_ms = session.duration_ms
        time_label.update(
            f"{format_duration(current_ms / 1000)} / "
            f"{format_duration(duration_ms / 1000) if duration_ms else '--:--'}"
        )
        seek_bar.update_playback(current_ms, duration_ms or 0)
        self._refresh_stream_lyrics(current_ms / 1000)

    def _finish_stream(self: "OpenAudioApp", message: str, tone: str) -> None:
        session = self.stream_session
        self.stream_session = None
        self.is_stream_loading = False
        self._stream_generation += 1
        if self._stream_timer is not None:
            self._stream_timer.stop()
            self._stream_timer = None
        if session is not None:
            try:
                session.close()
            except Exception as exc:
                message = f"{message}: {exc}"
                tone = "error"
        self._set_stream_play_pause_button("PLAY", disabled=False)
        self._set_stream_stop_button("STOP", visible=False)
        self._reset_stream_visuals()
        self._refresh_stream_queue_ui()
        self._set_stream_status(message, tone)

    def _auto_advance_stream(self: "OpenAudioApp") -> None:
        next_index = self.playback_queue.next_index(auto=True)
        if next_index is None:
            self._finish_stream("PLAYBACK FINISHED", "ok")
            return
        close_error = self._detach_stream_session()
        if close_error is not None:
            logger.warning("Could not close finished stream: %s", close_error)
        self._start_queue_entry(next_index)

    def _start_queue_entry(self: "OpenAudioApp", index: int) -> None:
        queue = self.playback_queue
        if not 0 <= index < len(queue.entries):
            return
        queue.index = index
        entry = queue.entries[index]
        self._refresh_stream_queue_ui()
        if entry.path is not None:
            if entry.path.is_file():
                self.start_local_stream(entry.path, entry.track)
            else:
                self._on_stream_error(
                    f"Local audio file not found: {entry.path}",
                    self._stream_generation,
                )
            return
        input_widget = self.query_one("#stream-track-input", Input)
        if entry.query:
            input_widget.value = entry.query
            self._stream_from_queue = True
            try:
                self.start_stream()
            finally:
                self._stream_from_queue = False
            return
        input_widget.value = (
            entry.track.source_url
            or f"{entry.track.artist_str} - {entry.track.title}"
        )
        self.start_stream(track=entry.track)

    def play_entries(
        self: "OpenAudioApp",
        entries: List[QueueEntry],
        start_index: int = 0,
        source_label: str = "",
    ) -> None:
        if not entries:
            self._set_stream_status("NOTHING TO PLAY", "error")
            return
        if self.is_stream_loading:
            self._set_stream_status("A track is already being prepared", "busy")
            return
        self.playback_queue.set_entries(entries, start_index, source_label)
        self._queue_failure_streak = 0
        self._refresh_stream_queue_ui()
        self._start_queue_entry(self.playback_queue.index)

    def enqueue_entries(
        self: "OpenAudioApp",
        entries: List[QueueEntry],
        source_label: str | None = None,
    ) -> int:
        if not entries:
            return 0
        if not self.playback_queue.entries and source_label:
            self.playback_queue.source_label = source_label
        self.playback_queue.append(entries)
        self._refresh_stream_queue_ui()
        count = len(entries)
        noun = "TRACK" if count == 1 else "TRACKS"
        self._set_stream_status(f"ADDED {count} {noun} TO QUEUE", "ok")
        return count

    def next_track(self: "OpenAudioApp") -> None:
        if not self.playback_queue.entries:
            self._set_stream_status("QUEUE IS EMPTY", "idle")
            return
        if self.is_stream_loading:
            self._set_stream_status("A track is already being prepared", "busy")
            return
        next_index = self.playback_queue.next_index(auto=False)
        if next_index is None:
            self._set_stream_status("END OF QUEUE", "idle")
            return
        self._start_queue_entry(next_index)

    def previous_track(self: "OpenAudioApp") -> None:
        if not self.playback_queue.entries:
            self._set_stream_status("QUEUE IS EMPTY", "idle")
            return
        if self.is_stream_loading:
            self._set_stream_status("A track is already being prepared", "busy")
            return
        previous_index = self.playback_queue.previous_index()
        if previous_index is None:
            if self.playback_queue.index >= 0:
                previous_index = self.playback_queue.index
            else:
                previous_index = self.playback_queue.next_index(auto=False)
        if previous_index is None:
            self._set_stream_status("START OF QUEUE", "idle")
            return
        self._start_queue_entry(previous_index)

    def action_stream_previous(self: "OpenAudioApp") -> None:
        self.previous_track()

    def action_stream_next(self: "OpenAudioApp") -> None:
        self.next_track()

    def toggle_stream_queue_panel(self: "OpenAudioApp") -> None:
        panel = self.query_one("#stream-queue-panel")
        if panel.has_class("hidden"):
            self._queue_panel_open = True
        else:
            self._queue_panel_open = False
        self._update_compact_layout(self.size.width)

    def toggle_queue_shuffle(self: "OpenAudioApp") -> None:
        enabled = self.playback_queue.toggle_shuffle()
        self._refresh_stream_queue_ui()
        self._set_stream_status(
            f"SHUFFLE {'ON' if enabled else 'OFF'}", "ok" if enabled else "idle"
        )

    def cycle_queue_repeat(self: "OpenAudioApp") -> None:
        mode = self.playback_queue.cycle_repeat()
        self._refresh_stream_queue_ui()
        self._set_stream_status(f"REPEAT {mode.upper()}", "ok" if mode != "off" else "idle")

    def _selected_queue_index(self: "OpenAudioApp") -> Optional[int]:
        table = self.query_one("#stream-queue-table", DataTable)
        row = table.cursor_row
        if row is None or not 0 <= row < len(self.playback_queue.entries):
            return None
        return row

    def _play_queue_row(self: "OpenAudioApp", row: int) -> None:
        if not 0 <= row < len(self.playback_queue.entries):
            return
        if self.is_stream_loading:
            self._set_stream_status("A track is already being prepared", "busy")
            return
        self._start_queue_entry(row)

    def remove_selected_queue_entry(self: "OpenAudioApp") -> None:
        index = self._selected_queue_index()
        if index is None:
            self._set_stream_status("SELECT A QUEUE TRACK FIRST", "error")
            return
        was_current = index == self.playback_queue.index
        if was_current:
            self.stop_stream(update_ui=True)
        self.playback_queue.remove(index)
        if was_current and self.playback_queue.index >= 0:
            self._refresh_stream_queue_ui()
            self._start_queue_entry(self.playback_queue.index)
            return
        if was_current:
            self._reset_stream_artwork()
            self._refresh_stream_queue_ui()
            self._set_stream_status("QUEUE EMPTY", "idle")
            return
        self._refresh_stream_queue_ui()
        self._set_stream_status("REMOVED FROM QUEUE", "idle")

    def clear_queue(self: "OpenAudioApp") -> None:
        had_entries = bool(self.playback_queue.entries) or (
            self.stream_session is not None
        )
        self.stop_stream(update_ui=True)
        self.playback_queue.clear()
        self._reset_stream_artwork()
        self._refresh_stream_queue_ui()
        self._set_stream_status(
            "QUEUE CLEARED" if had_entries else "QUEUE IS EMPTY", "idle"
        )

    def _refresh_stream_queue_ui(self: "OpenAudioApp") -> None:
        try:
            table = self.query_one("#stream-queue-table", DataTable)
            source = self.query_one("#stream-queue-source", Label)
            empty = self.query_one("#stream-queue-empty", Label)
            shuffle_btn = self.query_one("#btn-stream-shuffle", Button)
            repeat_btn = self.query_one("#btn-stream-repeat", Button)
            prev_btn = self.query_one("#btn-stream-prev", Button)
            next_btn = self.query_one("#btn-stream-next", Button)
            q_prev_btn = self.query_one("#btn-queue-prev", Button)
            q_next_btn = self.query_one("#btn-queue-next", Button)
        except Exception:
            return
        queue = self.playback_queue
        table.clear()
        if not queue.entries:
            table.add_class("hidden")
            empty.remove_class("hidden")
        else:
            table.remove_class("hidden")
            empty.add_class("hidden")
            for index, entry in enumerate(queue.entries):
                marker = "▶" if index == queue.index else str(index + 1)
                duration = (
                    format_duration(entry.track.duration_seconds)
                    if entry.track.duration_seconds
                    else "--:--"
                )
                table.add_row(
                    marker,
                    entry.track.title or "Unknown title",
                    entry.track.artist_str,
                    duration,
                    key=str(index),
                )
        source.update(f"PLAYING FROM: {queue.source_label or '—'}")
        shuffle_btn.label = f"SHUFFLE: {'ON' if queue.shuffle else 'OFF'}"
        repeat_btn.label = f"REPEAT: {queue.repeat.upper()}"
        has_next = queue.next_index(auto=False) is not None
        has_prev = bool(queue.entries) and queue.index >= 0
        next_btn.disabled = not has_next
        prev_btn.disabled = not has_prev
        q_next_btn.disabled = not has_next
        q_prev_btn.disabled = not has_prev

