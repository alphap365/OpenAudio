"""Stream tab: playback, synced lyrics, and cover art."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, List, Optional, Tuple

from bisect import bisect_right
from pathlib import Path

from PIL import Image as PILImage
from rich.text import Text
from textual import work
from textual.containers import VerticalScroll
from textual.widgets import Button, Input, Label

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

    def start_stream(self: "OpenAudioApp", track: Optional[TrackMetadata] = None) -> None:
        if self.is_stream_loading:
            self._set_stream_status("A track is already being prepared", "busy")
            return

        query = self.query_one("#stream-track-input", Input).value.strip()
        if not track and not query:
            self._set_stream_status("Enter a song query or track URL", "error")
            return

        if self.stream_session is not None:
            self.stop_stream(update_ui=False)
        self._reset_stream_lyrics()
        self._reset_stream_artwork()

        self._stream_generation += 1
        generation = self._stream_generation
        self.is_stream_loading = True
        self._set_stream_status("RESOLVING TRACK AND STARTING PLAYER...", "busy")
        self.query_one("#btn-stream-play", Button).disabled = True
        self.query_one("#btn-stream-pause", Button).disabled = True
        self.query_one("#btn-stream-stop", Button).disabled = False
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
        self.run_stream_worker(query, generation, track)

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
        self.query_one("#btn-stream-play", Button).disabled = True
        self.query_one("#btn-stream-pause", Button).disabled = True
        self.query_one("#btn-stream-stop", Button).disabled = False
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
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
                session.close()
                return
            self.app.call_from_thread(
                self._on_stream_ready, session, track, generation, path
            )
            session = None
        except Exception as exc:
            if session is not None:
                session.close()
            self.app.call_from_thread(self._on_stream_error, str(exc), generation)

    @work(thread=True)
    def run_stream_worker(
        self: "OpenAudioApp", query: str, generation: int, track: Optional[TrackMetadata] = None
    ) -> None:
        session: Optional[VLCStreamSession] = None
        try:
            if track is None:
                playlist = DownloadPipeline.resolve_input(
                    query,
                    spotify_client_id=self.config.get("spotify_client_id", ""),
                    spotify_client_secret=self.config.get("spotify_client_secret", ""),
                    search_source=self.active_search_source,
                )
                if len(playlist.tracks) != 1:
                    raise RuntimeError(
                        "The Stream tab currently supports one track at a time."
                    )
                track = playlist.tracks[0]

            session = AudioStreamer.open_session(track)
            session.play()
            session.wait_until_playing()
            if generation != self._stream_generation:
                session.close()
                return

            self.app.call_from_thread(
                self._on_stream_ready, session, track, generation
            )
            session = None
        except Exception as exc:
            if session is not None:
                session.close()
            self.app.call_from_thread(
                self._on_stream_error, str(exc), generation
            )

    def _on_stream_ready(
        self: "OpenAudioApp",
        session: VLCStreamSession,
        track: TrackMetadata,
        generation: int,
        path: Path | None = None,
    ) -> None:
        if generation != self._stream_generation:
            session.close()
            return

        self.stream_session = session
        self.is_stream_loading = False
        self._remember_current_track(track, path)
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
        self.query_one("#btn-stream-play", Button).disabled = False
        self.query_one("#btn-stream-pause", Button).disabled = False
        self.query_one("#btn-stream-pause", Button).label = "PAUSE"
        self.query_one("#btn-stream-stop", Button).disabled = False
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
        self.app.call_from_thread(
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
        self.app.call_from_thread(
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
        self.query_one("#stream-lyrics-preview", Label).update(preview)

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
        full.remove_children()
        self.call_after_refresh(self._scroll_stream_card_to_top)

    def _on_stream_error(self: "OpenAudioApp", message: str, generation: int) -> None:
        if generation != self._stream_generation:
            return
        self.is_stream_loading = False
        self.query_one("#btn-stream-play", Button).disabled = False
        self.query_one("#btn-stream-pause", Button).disabled = True
        self.query_one("#btn-stream-stop", Button).disabled = True
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
        self.query_one("#stream-header", Label).update("STREAM")
        self._set_stream_status(f"ERROR: {message}", "error")

    def toggle_stream_pause(self: "OpenAudioApp") -> None:
        session = self.stream_session
        if session is None:
            return

        pause_button = self.query_one("#btn-stream-pause", Button)
        try:
            if session.state == session.vlc.State.Paused:
                session.resume()
                pause_button.label = "PAUSE"
                self._set_stream_status("PLAYING", "ok")
            else:
                session.pause()
                pause_button.label = "RESUME"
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
            self.query_one("#btn-stream-play", Button).disabled = False
            self.query_one("#btn-stream-pause", Button).disabled = True
            self.query_one("#btn-stream-stop", Button).disabled = True
            self.query_one("#stream-seek-bar", SeekBar).disabled = True
            self._reset_stream_lyrics()
            if close_error:
                self._set_stream_status(f"STOP ERROR: {close_error}", "error")
            else:
                self._set_stream_status(
                    "CANCELLED" if was_loading else "STOPPED", "idle"
                )
        elif close_error:
            raise close_error

    def _refresh_stream_progress(self: "OpenAudioApp") -> None:
        session = self.stream_session
        if session is None:
            return

        try:
            state = session.state
        except Exception as exc:
            self._finish_stream(f"PLAYER ERROR: {exc}", "error")
            return
        if state == session.vlc.State.Ended:
            self._finish_stream("PLAYBACK FINISHED", "ok")
            return
        if state == session.vlc.State.Error:
            self._finish_stream("VLC REPORTED A PLAYBACK ERROR", "error")
            return

        current_ms = session.current_time_ms
        duration_ms = session.duration_ms
        self.query_one("#stream-time-label", Label).update(
            f"{format_duration(current_ms / 1000)} / "
            f"{format_duration(duration_ms / 1000) if duration_ms else '--:--'}"
        )
        if duration_ms:
            self.query_one("#stream-seek-bar", SeekBar).update_playback(
                current_ms, duration_ms
            )
        else:
            self.query_one("#stream-seek-bar", SeekBar).update_playback(
                current_ms, 0
            )
        self._refresh_stream_lyrics(current_ms / 1000)

    def _finish_stream(self: "OpenAudioApp", message: str, tone: str) -> None:
        session = self.stream_session
        self.stream_session = None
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
        self.query_one("#btn-stream-play", Button).disabled = False
        self.query_one("#btn-stream-pause", Button).disabled = True
        self.query_one("#btn-stream-stop", Button).disabled = True
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
        self._reset_stream_lyrics()
        self._set_stream_status(message, tone)

