"""Textual application shell: layout, tabs, and event dispatch."""

import asyncio
import logging
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar

from PIL import Image as PILImage
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    ProgressBar,
    Select,
    Static,
)

from openaudio import __version__
from openaudio.core.config import get_download_options, load_config
from openaudio.core.streaming import VLCStreamSession
from openaudio.domain.models import TrackMetadata
from openaudio.library.repository import LibraryItem, MusicLibrary
from openaudio.utils.system import get_default_music_dir

from .download import DownloadTabMixin
from .library import LibraryTabMixin
from .queue import PlaybackQueue
from .search import SearchTabMixin
from .settings import SettingsTabMixin
from .stream import StreamTabMixin
from .styles import BANNER_BLOCK
from .styles import CSS as APP_CSS
from .widgets import AlbumArt, LyricLine, SeekBar

logger = logging.getLogger(__name__)


class OpenAudioApp(
    StreamTabMixin,
    SearchTabMixin,
    LibraryTabMixin,
    DownloadTabMixin,
    SettingsTabMixin,
    App,
):
    TITLE = f"OPENAUDIO v{__version__}"
    SUB_TITLE = ""

    CSS = APP_CSS

    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("1", "switch_tab('download')", "[ 1: Download ]", show=True),
        Binding("2", "switch_tab('search')", "[ 2: Search ]", show=True),
        Binding("3", "switch_tab('stream')", "[ 3: Stream ]", show=True),
        Binding("4", "switch_tab('library')", "[ 4: Library ]", show=True),
        Binding("5", "switch_tab('settings')", "[ 5: Settings ]", show=True),
        Binding("f1", "switch_tab('download')", "", show=False),
        Binding("f2", "switch_tab('search')", "", show=False),
        Binding("f3", "switch_tab('stream')", "", show=False),
        Binding("f4", "switch_tab('library')", "", show=False),
        Binding("f5", "switch_tab('settings')", "", show=False),
        Binding("tab", "next_tab", "", show=False),
        Binding(
            "shift+left",
            "stream_previous",
            "[ Shift+←: Prev ]",
            show=True,
            priority=True,
        ),
        Binding(
            "shift+right",
            "stream_next",
            "[ Shift+→: Next ]",
            show=True,
            priority=True,
        ),
        Binding(
            "shift+delete",
            "delete_playlist_shortcut",
            "",
            show=False,
        ),
        Binding("ctrl+c", "quit_app", "[ Ctrl+C: Quit ]", show=True),
    ]

    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.download_options = get_download_options()
        self._shutting_down = False
        self.is_downloading = False
        self.download_cancel_event: threading.Event | None = None
        self.download_pause_event: threading.Event | None = None
        self.active_tab = "download"
        self.library: MusicLibrary | None = None
        self.library_items_cache: list[LibraryItem] = []
        self._library_lock = threading.RLock()
        self.current_track: TrackMetadata | None = None
        self.current_track_path: Path | None = None
        self.current_library_id: int | None = None
        self.stream_session: VLCStreamSession | None = None
        self.is_stream_loading = False
        self._stream_generation = 0
        self._stream_timer = None
        self.playback_queue = PlaybackQueue()
        self._queue_failure_streak = 0
        self._stream_from_queue = False
        self._queue_panel_open: bool | None = None
        self.active_library_tab = "songs"
        self.expanded_playlists: set[str] = set()
        self.selected_playlist_key = "liked"
        self.selected_playlist_track: tuple[str, LibraryItem] | None = None
        self.library_playlist_rows_cache: list[dict] = []
        self.library_playlist_tracks_cache: dict[str, list[LibraryItem]] = {}
        self.library_artist_cache: list[tuple[str, int, int]] = []
        self.library_artist_tracks_cache: list[LibraryItem] = []
        self.library_selected_artist: str | None = None
        self._stream_lyrics: list[tuple[float, str]] = []
        self._stream_lyric_times: list[float] = []
        self._stream_lyric_index = -1
        self._stream_lyric_widgets: list[LyricLine] = []
        self._stream_lyrics_expanded = False
        self._stream_art_cache: dict[str, PILImage.Image] = {}
        self.search_debounce_task: asyncio.Task | None = None
        self._search_generation = 0
        self.search_results_cache: list[dict] = []
        self._settings_status_timer = None
        self._activity_status = "READY"
        self._spinner_index = 0
        self._spinner_frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

        self.selected_format = self.config.get("format", "mp3").lower()
        self.selected_bitrate = self.config.get("bitrate", "320k")
        self.embed_cover = self.config.get("embed_cover", True)
        self.fetch_lyrics = self.config.get("fetch_lyrics", True)
        self.romanize_lyrics = self.config.get("romanize_lyrics", True)
        self.save_lrc = self.config.get("save_lrc", False)
        self.save_m3u = self.config.get("save_m3u", False)
        self.overwrite = self.config.get("overwrite", False)
        self.fill_missing_metadata = self.config.get("fill_missing_metadata", True)
        self.auto_index_downloads = self.config.get("auto_index_downloads", True)
        self.auto_save_playlists = self.config.get("auto_save_playlists", True)
        self.scan_library_on_start = self.config.get("scan_library_on_start", False)
        self.search_source = str(self.config.get("search_source", "auto")).lower()
        if self.search_source not in ("auto", "spotify", "ytmusic"):
            self.search_source = "auto"
        self.active_search_source = self.search_source
        try:
            self.concurrent_downloads = max(
                1, min(5, int(self.config.get("concurrent_downloads", 3)))
            )
        except Exception:
            self.concurrent_downloads = 3

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Horizontal(classes="top-tab-bar"):
            yield Button("DOWNLOAD", id="tab-btn-download", classes="tab-btn-active")
            yield Button("SEARCH", id="tab-btn-search", classes="tab-btn")
            yield Button("STREAM", id="tab-btn-stream", classes="tab-btn")
            yield Button("LIBRARY", id="tab-btn-library", classes="tab-btn")
            yield Button("SETTINGS", id="tab-btn-settings", classes="tab-btn")

        with Vertical(id="pane-download", classes="tab-pane-view"):
            with Center():
                with Vertical(id="download-monitor", classes="monitor-card hidden"):
                    with Horizontal(classes="monitor-top"):
                        yield Label(
                            "● READY",
                            id="activity-indicator",
                            classes="activity-indicator",
                        )
                        yield Label("", id="monitor-counter", classes="monitor-counter")
                    yield Label(
                        "DOWNLOADING", id="monitor-title", classes="monitor-header"
                    )
                    yield Label("", id="track-info-label", classes="monitor-track")
                    with Horizontal(classes="progress-row"):
                        yield Label("TRACK", classes="progress-label")
                        yield ProgressBar(
                            total=100,
                            show_eta=False,
                            id="track-progress",
                            classes="monitor-bar",
                        )
                        yield Label(
                            "0%", id="track-percent", classes="progress-percent"
                        )
                    with Horizontal(classes="progress-meta"):
                        yield Label("", id="track-speed", classes="meta-item")
                        yield Label("", id="track-eta", classes="meta-item")
                    with Horizontal(classes="progress-row"):
                        yield Label("QUEUE", classes="progress-label")
                        yield ProgressBar(
                            total=100,
                            show_eta=False,
                            id="batch-progress",
                            classes="monitor-bar",
                        )
                        yield Label(
                            "0%", id="batch-percent", classes="progress-percent"
                        )
                    yield Label("0 / 0 tracks", id="batch-label", classes="batch-label")
                    yield Label("", id="metrics-label", classes="monitor-metrics")

            with Vertical(id="download-entry", classes="download-entry"):
                with Center():
                    yield Static(
                        Text(BANNER_BLOCK, no_wrap=True),
                        id="download-banner",
                        classes="banner-text",
                    )

                with Center():
                    yield Input(
                        placeholder="Enter Spotify or YouTube link, or type song name...",
                        id="download-url-input",
                        classes="center-input",
                    )

                with Center():
                    with Horizontal(classes="download-actions"):
                        yield Button(
                            "DOWNLOAD", id="btn-start-download", classes="btn-primary"
                        )
                        yield Button(
                            "CLEAR", id="btn-clear-input", classes="btn-secondary"
                        )

            with Center():
                with Horizontal(
                    id="download-controls", classes="download-controls hidden"
                ):
                    yield Button(
                        "PAUSE",
                        id="btn-pause-download",
                        classes="btn-secondary",
                        disabled=True,
                    )
                    yield Button(
                        "CANCEL",
                        id="btn-cancel-download",
                        classes="btn-secondary",
                        disabled=True,
                    )

        with Vertical(id="pane-search", classes="tab-pane-view hidden"):
            yield Label("LIVE MUSIC SEARCH & DISCOVERY", classes="section-header")

            with Center():
                yield Input(
                    placeholder="Search your library and online catalogs...",
                    id="live-search-input",
                    classes="center-input",
                )

            yield Label(
                "Search your local library and selected catalog",
                id="search-status",
                classes="search-status search-status-idle",
            )

            with Center(classes="search-table-container"):
                yield DataTable(
                    id="search-data-table", classes="search-table", zebra_stripes=True
                )

            with Horizontal(classes="btn-row search-actions"):
                yield Button(
                    "DOWNLOAD", id="btn-download-search-selected", classes="btn-primary"
                )
                yield Button(
                    "STREAM", id="btn-stream-search-selected", classes="btn-primary"
                )
                yield Button("CLEAR", id="btn-clear-search", classes="btn-secondary")

        with Vertical(id="pane-stream", classes="tab-pane-view hidden"):
            with Horizontal(id="stream-layout", classes="stream-layout"):
                with VerticalScroll(classes="stream-card"):
                    with Horizontal(classes="stream-header-row"):
                        yield Label(
                            "STREAM A TRACK",
                            id="stream-header",
                            classes="section-header stream-header-label",
                        )
                        yield Button(
                            "QUEUE",
                            id="btn-stream-queue-toggle",
                            classes="stream-queue-toggle",
                        )
                    yield Input(
                        placeholder="Enter a song, single-track URL, or playlist URL...",
                        id="stream-track-input",
                        classes="stream-input",
                    )
                    with Horizontal(classes="stream-row stream-transport"):
                        yield Button(
                            "«",
                            id="btn-stream-prev",
                            classes="stream-action btn-secondary",
                        )
                        yield Button(
                            "PLAY",
                            id="btn-stream-play-pause",
                            classes="stream-action btn-primary",
                        )
                        yield Button(
                            "STOP",
                            id="btn-stream-stop",
                            classes="stream-action btn-secondary hidden",
                            disabled=True,
                        )
                        yield Button(
                            "»",
                            id="btn-stream-next",
                            classes="stream-action btn-secondary",
                        )
                    with Center(classes="stream-art-wrap"):
                        yield AlbumArt(id="stream-art", classes="stream-art hidden")
                    yield Label(
                        "", id="stream-track-label", classes="stream-title hidden"
                    )
                    yield Label(
                        "", id="stream-artist-label", classes="stream-artist hidden"
                    )
                    yield Label(
                        "", id="stream-album-label", classes="stream-album hidden"
                    )
                    yield SeekBar(
                        id="stream-seek-bar",
                        classes="stream-seek-bar",
                        disabled=True,
                    )
                    yield Label(
                        "00:00 / 00:00", id="stream-time-label", classes="stream-time"
                    )
                    yield Label(
                        "",
                        id="stream-lyrics-preview",
                        classes="stream-lyrics-preview hidden",
                    )
                    yield Button(
                        "SHOW FULL LYRICS",
                        id="btn-stream-lyrics-toggle",
                        classes="stream-lyrics-toggle hidden",
                    )
                    yield VerticalScroll(
                        id="stream-lyrics-full",
                        classes="stream-lyrics-full hidden",
                    )
                    yield Label(
                        "Click a lyric line or the timeline to seek; ← / → fine-tune; "
                        "Shift+← / Shift+→ previous / next",
                        id="stream-status",
                        classes="stream-status stream-status-idle",
                    )
                with VerticalScroll(
                    id="stream-queue-panel", classes="stream-queue-panel"
                ):
                    with Horizontal(classes="queue-header-row"):
                        yield Label(
                            "QUEUE",
                            classes="section-header queue-header-label",
                        )
                        yield Button(
                            "HIDE",
                            id="btn-stream-queue-close",
                            classes="stream-queue-toggle queue-close-btn",
                        )
                    yield Label(
                        "PLAYING FROM: —",
                        id="stream-queue-source",
                        classes="queue-source",
                    )
                    yield DataTable(
                        id="stream-queue-table",
                        classes="stream-queue-table",
                        zebra_stripes=True,
                    )
                    yield Label(
                        "QUEUE IS EMPTY · PLAY FROM LIBRARY, SEARCH, OR ADD A LINK",
                        id="stream-queue-empty",
                        classes="queue-empty",
                    )
                    with Horizontal(classes="queue-controls"):
                        yield Button(
                            "« PREV",
                            id="btn-queue-prev",
                            classes="btn-secondary queue-btn",
                        )
                        yield Button(
                            "NEXT »",
                            id="btn-queue-next",
                            classes="btn-secondary queue-btn",
                        )
                    with Horizontal(classes="queue-controls"):
                        yield Button(
                            "SHUFFLE: OFF",
                            id="btn-stream-shuffle",
                            classes="btn-secondary queue-btn",
                        )
                        yield Button(
                            "REPEAT: OFF",
                            id="btn-stream-repeat",
                            classes="btn-secondary queue-btn",
                        )
                    with Horizontal(classes="queue-controls"):
                        yield Button(
                            "REMOVE",
                            id="btn-queue-remove",
                            classes="btn-secondary queue-btn",
                        )
                        yield Button(
                            "CLEAR",
                            id="btn-queue-clear",
                            classes="btn-secondary queue-btn",
                        )

        with Vertical(id="pane-library", classes="tab-pane-view hidden"):
            yield Label(
                "LOCAL MUSIC LIBRARY",
                classes="section-header library-section-header",
            )
            with Center(), Horizontal(classes="library-subtab-bar"):
                yield Button(
                    "SONGS",
                    id="lib-tab-songs",
                    classes="lib-subtab lib-subtab-active",
                )
                yield Button(
                    "PLAYLISTS",
                    id="lib-tab-playlists",
                    classes="lib-subtab",
                )
                yield Button(
                    "ARTISTS",
                    id="lib-tab-artists",
                    classes="lib-subtab",
                )
            with Center():
                yield Input(
                    placeholder="Search local tracks...",
                    id="library-search-input",
                    classes="center-input library-search-input",
                )
            yield Label("0 TRACK(S)", id="library-status", classes="library-status")
            with Vertical(id="library-songs-panel", classes="library-subpane"):
                with Center(classes="search-table-container library-table-container"):
                    yield DataTable(
                        id="library-table",
                        classes="library-table",
                        zebra_stripes=True,
                    )
                with Center():
                    with Horizontal(classes="library-action-stack"):
                        yield Button(
                            "SCAN", id="btn-library-scan", classes="btn-secondary"
                        )
                        yield Button(
                            "PLAY", id="btn-library-play", classes="btn-primary"
                        )
                        yield Button(
                            "FAVORITE",
                            id="btn-library-favorite",
                            classes="btn-secondary",
                        )
                        yield Button(
                            "QUEUE",
                            id="btn-library-queue",
                            classes="btn-secondary",
                        )
                        yield Button(
                            "FIX TAGS", id="btn-library-repair", classes="btn-secondary"
                        )
                with Center():
                    with Horizontal(classes="library-playlist-row"):
                        yield Select(
                            [],
                            prompt="ADD TO PLAYLIST",
                            id="library-playlist-select",
                            classes="library-playlist-select",
                        )
                        yield Button(
                            "ADD",
                            id="btn-library-playlist-add",
                            classes="btn-secondary library-add-btn",
                        )
            with Vertical(
                id="library-playlists-panel",
                classes="library-subpane hidden",
            ):
                with Center():
                    with Horizontal(classes="library-playlist-toolbar"):
                        yield Input(
                            placeholder="Search playlists...",
                            id="library-playlist-search",
                            classes="library-playlist-input",
                        )
                        yield Button(
                            "NEW PLAYLIST",
                            id="btn-library-playlist-create",
                            classes="btn-secondary library-playlist-create-btn",
                        )
                with Center(classes="search-table-container library-table-container"):
                    yield DataTable(
                        id="library-playlists-table",
                        classes="library-table library-playlists-table",
                        zebra_stripes=True,
                    )
                with Center():
                    with Horizontal(
                        classes="library-action-stack library-playlist-actions"
                    ):
                        yield Button(
                            "PLAY",
                            id="btn-playlist-play",
                            classes="btn-primary",
                        )
                        yield Button(
                            "QUEUE",
                            id="btn-playlist-queue",
                            classes="btn-secondary",
                        )
                        yield Button(
                            "REMOVE",
                            id="btn-playlist-remove-track",
                            classes="btn-secondary",
                        )
                        yield Button(
                            "RENAME",
                            id="btn-playlist-rename",
                            classes="btn-secondary",
                        )
                        yield Button(
                            "DELETE",
                            id="btn-playlist-delete",
                            classes="btn-secondary",
                        )
            with Vertical(
                id="library-artists-panel",
                classes="library-subpane hidden",
            ):
                with Center(classes="search-table-container library-table-container"):
                    yield DataTable(
                        id="library-artists-table",
                        classes="library-table library-artists-table",
                        zebra_stripes=True,
                    )
                with Center(classes="search-table-container library-table-container"):
                    yield DataTable(
                        id="library-artist-tracks-table",
                        classes="library-table library-artist-tracks-table",
                        zebra_stripes=True,
                    )
                with Center():
                    with Horizontal(classes="library-action-stack"):
                        yield Button(
                            "PLAY ARTIST",
                            id="btn-artist-play",
                            classes="btn-primary",
                        )
                        yield Button(
                            "QUEUE ARTIST",
                            id="btn-artist-queue",
                            classes="btn-secondary",
                        )
                        yield Button(
                            "PLAY TRACK",
                            id="btn-artist-play-track",
                            classes="btn-secondary",
                        )

        with Vertical(id="pane-settings", classes="tab-pane-view hidden"):
            with Center():
                with VerticalScroll(classes="settings-card"):
                    yield Label("AUDIO FORMAT", classes="settings-subheader")
                    with Horizontal(classes="toggle-row"):
                        for fmt in ["mp3", "flac", "opus", "wav", "m4a"]:
                            is_act = fmt == self.selected_format
                            cls_name = "toggle-btn-active" if is_act else "toggle-btn"
                            yield Button(fmt.upper(), id=f"fmt-{fmt}", classes=cls_name)

                    bitrate_cls = "" if self.selected_format == "mp3" else "hidden"
                    with Vertical(id="section-bitrate", classes=bitrate_cls):
                        yield Label("BITRATE", classes="settings-subheader")
                        with Horizontal(classes="toggle-row"):
                            for br in ["320k", "256k", "192k", "128k"]:
                                is_act = br == self.selected_bitrate
                                cls_name = (
                                    "toggle-btn-active" if is_act else "toggle-btn"
                                )
                                yield Button(br, id=f"br-{br}", classes=cls_name)

                    yield Label(
                        "CONCURRENT DOWNLOADS (1-5 SONGS)", classes="settings-subheader"
                    )
                    with Horizontal(classes="toggle-row"):
                        for c in [1, 2, 3, 4, 5]:
                            is_act = c == self.concurrent_downloads
                            cls_name = "toggle-btn-active" if is_act else "toggle-btn"
                            yield Button(str(c), id=f"concurrent-{c}", classes=cls_name)

                    yield Label("SEARCH & DISCOVERY", classes="settings-subheader")
                    with Horizontal(classes="toggle-row"):
                        for source, label in (
                            ("auto", "AUTO"),
                            ("spotify", "SPOTIFY"),
                            ("ytmusic", "YTMUSIC"),
                        ):
                            is_act = source == self.search_source
                            cls_name = "toggle-btn-active" if is_act else "toggle-btn"
                            yield Button(label, id=f"source-{source}", classes=cls_name)

                    fill_cls = (
                        "toggle-btn-active"
                        if self.fill_missing_metadata
                        else "toggle-btn"
                    )
                    with Horizontal(classes="toggle-row"):
                        yield Button(
                            f"FILL MISSING METADATA: {'ON' if self.fill_missing_metadata else 'OFF'}",
                            id="toggle-fill-tags",
                            classes=fill_cls,
                        )
                    yield Label(
                        "Live search and song-name lookups use this catalog. "
                        "Direct links use their own service; audio comes from YouTube.",
                        classes="settings-help",
                    )

                    yield Label("OUTPUT DIRECTORY", classes="settings-subheader")
                    yield Input(
                        value=str(
                            self.config.get("output_dir", get_default_music_dir())
                        ),
                        id="setting-output-dir",
                        classes="settings-input",
                    )

                    yield Label("OPTIONS", classes="settings-subheader")
                    with Horizontal(classes="toggle-row"):
                        art_cls = (
                            "toggle-btn-active" if self.embed_cover else "toggle-btn"
                        )
                        yield Button(
                            f"ARTWORK: {'ON' if self.embed_cover else 'OFF'}",
                            id="toggle-artwork",
                            classes=art_cls,
                        )

                        lyr_cls = (
                            "toggle-btn-active" if self.fetch_lyrics else "toggle-btn"
                        )
                        yield Button(
                            f"LYRICS: {'ON' if self.fetch_lyrics else 'OFF'}",
                            id="toggle-lyrics",
                            classes=lyr_cls,
                        )

                        rom_cls = (
                            "toggle-btn-active"
                            if self.romanize_lyrics
                            else "toggle-btn"
                        )
                        yield Button(
                            f"ROMANIZE: {'ON' if self.romanize_lyrics else 'OFF'}",
                            id="toggle-romanize",
                            classes=rom_cls,
                            disabled=not self.fetch_lyrics,
                        )

                    with Horizontal(classes="toggle-row"):
                        lrc_cls = "toggle-btn-active" if self.save_lrc else "toggle-btn"
                        yield Button(
                            f"SAVE LRC: {'ON' if self.save_lrc else 'OFF'}",
                            id="toggle-save-lrc",
                            classes=lrc_cls,
                            disabled=not self.fetch_lyrics,
                        )

                        ovr_cls = (
                            "toggle-btn-active" if self.overwrite else "toggle-btn"
                        )
                        yield Button(
                            f"OVERWRITE: {'ON' if self.overwrite else 'OFF'}",
                            id="toggle-overwrite",
                            classes=ovr_cls,
                        )

                    with Horizontal(classes="toggle-row"):
                        m3u_cls = "toggle-btn-active" if self.save_m3u else "toggle-btn"
                        yield Button(
                            f"SAVE M3U: {'ON' if self.save_m3u else 'OFF'}",
                            id="toggle-save-m3u",
                            classes=m3u_cls,
                        )

                    yield Label(
                        "Synced LRC export requires lyrics to be enabled. "
                        "Romanize converts non-Latin lyrics (Indic, Arabic, "
                        "Cyrillic, Korean, CJK, and more) to Latin letters. "
                        "SAVE M3U writes an .m3u8 playlist beside multi-track downloads.",
                        classes="settings-help",
                    )

                    with Horizontal(classes="btn-row"):
                        yield Button(
                            "SAVE SETTINGS",
                            id="btn-save-settings",
                            classes="btn-primary",
                        )

                    yield Label(
                        "", id="settings-status-label", classes="settings-status"
                    )

                    with Vertical(classes="settings-about"):
                        yield Label("ABOUT", classes="settings-subheader")
                        yield Label(
                            f"OpenAudio v{__version__}", classes="about-version"
                        )
                        yield Label(
                            "© 2026 OpenAudio · MIT License",
                            classes="about-copyright",
                        )
                        with Horizontal(classes="about-row"):
                            yield Button(
                                "GITHUB",
                                id="btn-about-github",
                                classes="about-link-btn",
                            )
                            yield Button(
                                "REPORT ISSUE",
                                id="btn-about-issues",
                                classes="about-link-btn",
                            )
                            yield Button(
                                "RELEASES",
                                id="btn-about-releases",
                                classes="about-link-btn",
                            )

        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#search-data-table", DataTable)
        table.cursor_type = "row"
        table.add_column("NO", width=4)
        table.add_column("TITLE", width=24)
        table.add_column("ARTIST", width=14)
        table.add_column("DURATION", width=10)
        table.add_column("SOURCE", width=8)
        library_table = self.query_one("#library-table", DataTable)
        library_table.cursor_type = "row"
        library_table.add_column("NO", width=4)
        library_table.add_column("TITLE", width=18)
        library_table.add_column("ARTIST", width=12)
        library_table.add_column("ALBUM", width=16)
        library_table.add_column("DURATION", width=8)
        library_table.add_column("♥", width=3)

        queue_table = self.query_one("#stream-queue-table", DataTable)
        queue_table.cursor_type = "row"
        queue_table.add_column("#", width=2)
        queue_table.add_column("TITLE", width=18)
        queue_table.add_column("ARTIST", width=12)
        queue_table.add_column("TIME", width=6)

        playlist_table = self.query_one("#library-playlists-table", DataTable)
        playlist_table.cursor_type = "row"
        playlist_table.add_column("", width=3)
        playlist_table.add_column("NAME", width=26)
        playlist_table.add_column("INFO", width=16)
        playlist_table.add_column("TIME", width=8)

        artists_table = self.query_one("#library-artists-table", DataTable)
        artists_table.cursor_type = "row"
        artists_table.add_column("ARTIST", width=30)
        artists_table.add_column("TRACKS", width=8)
        artists_table.add_column("ALBUMS", width=8)

        artist_tracks_table = self.query_one("#library-artist-tracks-table", DataTable)
        artist_tracks_table.cursor_type = "row"
        artist_tracks_table.add_column("NO", width=4)
        artist_tracks_table.add_column("TITLE", width=22)
        artist_tracks_table.add_column("ALBUM", width=18)
        artist_tracks_table.add_column("DURATION", width=8)

        self._update_compact_layout(self.size.width)
        self._refresh_stream_queue_ui()
        self.set_interval(0.12, self._animate_activity)

    def on_resize(self, event: Resize) -> None:
        self._update_compact_layout(event.size.width)

    def _update_compact_layout(self, width: int) -> None:
        if width < 56:
            self.add_class("compact-ui")
        else:
            self.remove_class("compact-ui")
        try:
            layout = self.query_one("#stream-layout")
            panel = self.query_one("#stream-queue-panel")
        except Exception:
            return
        narrow = width < 100
        layout.set_class(narrow, "stream-narrow")
        if narrow:
            show_queue = self._queue_panel_open is True
        else:
            show_queue = self._queue_panel_open is not False
        panel.set_class(not show_queue, "hidden")
        layout.set_class(narrow and show_queue, "stream-queue-open")

    def _set_activity(self, status: str) -> None:
        self._activity_status = status
        self._render_activity()

    def _remember_current_track(
        self, track: TrackMetadata, path: Path | None = None
    ) -> None:
        self.current_track = track
        self.current_track_path = path
        self.current_library_id = None

    def _animate_activity(self) -> None:
        if self._activity_status not in ("READY", "COMPLETE", "FAILED"):
            self._spinner_index = (self._spinner_index + 1) % len(self._spinner_frames)
        self._render_activity()

    def _render_activity(self) -> None:
        try:
            label = self.query_one("#activity-indicator", Label)
        except Exception:
            return

        symbols = {"READY": "●", "COMPLETE": "✓", "PARTIAL": "!", "FAILED": "✕"}
        symbol = symbols.get(
            self._activity_status,
            self._spinner_frames[self._spinner_index],
        )
        label.update(f"{symbol} STATUS: {self._activity_status}")

    def action_switch_tab(self, tab_name: str) -> None:
        self.active_tab = tab_name

        p_dl = self.query_one("#pane-download", Vertical)
        p_sr = self.query_one("#pane-search", Vertical)
        p_sm = self.query_one("#pane-stream", Vertical)
        p_lb = self.query_one("#pane-library", Vertical)
        p_st = self.query_one("#pane-settings", Vertical)

        b_dl = self.query_one("#tab-btn-download", Button)
        b_sr = self.query_one("#tab-btn-search", Button)
        b_sm = self.query_one("#tab-btn-stream", Button)
        b_lb = self.query_one("#tab-btn-library", Button)
        b_st = self.query_one("#tab-btn-settings", Button)

        for p, b in [
            (p_dl, b_dl),
            (p_sr, b_sr),
            (p_sm, b_sm),
            (p_lb, b_lb),
            (p_st, b_st),
        ]:
            p.add_class("hidden")
            b.remove_class("tab-btn-active")
            b.add_class("tab-btn")

        if tab_name == "download":
            p_dl.remove_class("hidden")
            b_dl.remove_class("tab-btn")
            b_dl.add_class("tab-btn-active")
            self.query_one("#download-url-input", Input).focus()
        elif tab_name == "search":
            p_sr.remove_class("hidden")
            b_sr.remove_class("tab-btn")
            b_sr.add_class("tab-btn-active")
            self.query_one("#live-search-input", Input).focus()
        elif tab_name == "stream":
            p_sm.remove_class("hidden")
            b_sm.remove_class("tab-btn")
            b_sm.add_class("tab-btn-active")
            self.query_one("#stream-track-input", Input).focus()
        elif tab_name == "library":
            p_lb.remove_class("hidden")
            b_lb.remove_class("tab-btn")
            b_lb.add_class("tab-btn-active")
            self.refresh_library_table()
            self.query_one("#library-search-input", Input).focus()
        elif tab_name == "settings":
            p_st.remove_class("hidden")
            b_st.remove_class("tab-btn")
            b_st.add_class("tab-btn-active")

    def action_next_tab(self) -> None:
        order = ["download", "search", "stream", "library", "settings"]
        idx = order.index(self.active_tab)
        next_idx = (idx + 1) % len(order)
        self.action_switch_tab(order[next_idx])

    def action_delete_playlist_shortcut(self) -> None:
        if self.active_tab != "library" or self.active_library_tab != "playlists":
            return
        self.delete_selected_playlist()

    def _call_ui(
        self: "OpenAudioApp",
        callback: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> bool:
        """Run a UI callback from a worker thread, ignoring teardown races.

        Returns False when the app is shutting down and the callback was not
        invoked, so callers can release resources that the UI would own.
        """
        if self._shutting_down or not self.is_running:
            return False
        try:
            self.call_from_thread(callback, *args, **kwargs)
            return True
        except Exception:
            # The app can finish shutting down between the check and the
            # dispatch. Losing a late progress/status update is harmless; an
            # unhandled worker exception during teardown is not.
            logger.debug("Dropped UI callback during shutdown", exc_info=True)
            return False

    def _cancel_background_work(self: "OpenAudioApp") -> None:
        self._shutting_down = True
        cancel_event = self.download_cancel_event
        if cancel_event is not None:
            cancel_event.set()
        pause_event = self.download_pause_event
        if pause_event is not None:
            pause_event.clear()
        debounce = self.search_debounce_task
        if debounce is not None and not debounce.done():
            debounce.cancel()
        self.search_debounce_task = None
        timer = getattr(self, "_settings_status_timer", None)
        if timer is not None:
            try:
                timer.stop()
            except Exception:
                pass
            self._settings_status_timer = None

    def action_quit_app(self) -> None:
        self._cancel_background_work()
        self.stop_stream(update_ui=False)
        self.exit()

    def on_unmount(self) -> None:
        self._cancel_background_work()
        self.stop_stream(update_ui=False)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id
        if not btn_id:
            return
        if btn_id.startswith(("fmt-", "br-", "concurrent-", "source-")) or btn_id in {
            "toggle-fill-tags",
            "toggle-artwork",
            "toggle-lyrics",
            "toggle-save-lrc",
            "toggle-save-m3u",
            "toggle-overwrite",
        }:
            self._mark_settings_unsaved()

        if btn_id == "tab-btn-download":
            self.action_switch_tab("download")
        elif btn_id == "tab-btn-search":
            self.action_switch_tab("search")
        elif btn_id == "tab-btn-stream":
            self.action_switch_tab("stream")
        elif btn_id == "tab-btn-library":
            self.action_switch_tab("library")
        elif btn_id == "tab-btn-settings":
            self.action_switch_tab("settings")

        elif btn_id == "btn-start-download":
            input_w = self.query_one("#download-url-input", Input)
            query = input_w.value.strip()
            if query:
                self.start_download_task(query)
        elif btn_id == "btn-clear-input":
            input_w = self.query_one("#download-url-input", Input)
            input_w.value = ""
            input_w.focus()
        elif btn_id == "btn-pause-download":
            self.toggle_download_pause()
        elif btn_id == "btn-cancel-download":
            self.cancel_download_task()

        elif btn_id == "btn-download-search-selected":
            self.download_selected_search_track()
        elif btn_id == "btn-stream-search-selected":
            self.stream_selected_search_track()
        elif btn_id == "btn-clear-search":
            input_w = self.query_one("#live-search-input", Input)
            input_w.value = ""
            table = self.query_one("#search-data-table", DataTable)
            table.clear()
            self.search_results_cache = []
            self._set_search_status(
                "Search your local library and selected catalog", "idle"
            )
            input_w.focus()
        elif btn_id == "btn-stream-play-pause":
            self.toggle_stream_playback()
        elif btn_id == "btn-stream-stop":
            self.stop_stream()
        elif btn_id == "btn-stream-prev" or btn_id == "btn-queue-prev":
            self.previous_track()
        elif btn_id == "btn-stream-next" or btn_id == "btn-queue-next":
            self.next_track()
        elif btn_id in ("btn-stream-queue-toggle", "btn-stream-queue-close"):
            self.toggle_stream_queue_panel()
        elif btn_id == "btn-stream-shuffle":
            self.toggle_queue_shuffle()
        elif btn_id == "btn-stream-repeat":
            self.cycle_queue_repeat()
        elif btn_id == "btn-queue-remove":
            self.remove_selected_queue_entry()
        elif btn_id == "btn-queue-clear":
            self.clear_queue()
        elif btn_id == "btn-stream-lyrics-toggle":
            self._toggle_stream_lyrics_expanded()
        elif btn_id == "btn-library-scan":
            self.scan_library_folder()
        elif btn_id == "btn-library-play":
            self.play_selected_library_track()
        elif btn_id == "btn-library-favorite":
            self.toggle_selected_library_favorite()
        elif btn_id == "btn-library-queue":
            self.queue_selected_library_track()
        elif btn_id == "btn-library-repair":
            self.repair_selected_metadata()
        elif btn_id == "btn-library-playlist-create":
            self.create_library_playlist()
        elif btn_id == "btn-library-playlist-add":
            self.add_selected_to_playlist()
        elif btn_id in ("lib-tab-songs", "lib-tab-playlists", "lib-tab-artists"):
            self.switch_library_tab(btn_id.removeprefix("lib-tab-"))
        elif btn_id == "btn-playlist-play":
            self.play_selected_playlist()
        elif btn_id == "btn-playlist-queue":
            self.queue_selected_playlist()
        elif btn_id == "btn-playlist-remove-track":
            self.remove_selected_playlist_track()
        elif btn_id == "btn-playlist-rename":
            self.rename_selected_playlist()
        elif btn_id == "btn-playlist-delete":
            self.delete_selected_playlist()
        elif btn_id == "btn-artist-play":
            self.play_selected_artist()
        elif btn_id == "btn-artist-queue":
            self.queue_selected_artist()
        elif btn_id == "btn-artist-play-track":
            self.play_selected_artist_track()

        elif btn_id.startswith("fmt-"):
            fmt = btn_id.replace("fmt-", "")
            self.selected_format = fmt
            for f in ["mp3", "flac", "opus", "wav", "m4a"]:
                btn = self.query_one(f"#fmt-{f}", Button)
                if f == fmt:
                    btn.remove_class("toggle-btn")
                    btn.add_class("toggle-btn-active")
                else:
                    btn.remove_class("toggle-btn-active")
                    btn.add_class("toggle-btn")

            bitrate_section = self.query_one("#section-bitrate", Vertical)
            if fmt == "mp3":
                bitrate_section.remove_class("hidden")
            else:
                bitrate_section.add_class("hidden")

        elif btn_id.startswith("br-"):
            br = btn_id.replace("br-", "")
            self.selected_bitrate = br
            for b in ["320k", "256k", "192k", "128k"]:
                btn = self.query_one(f"#br-{b}", Button)
                if b == br:
                    btn.remove_class("toggle-btn")
                    btn.add_class("toggle-btn-active")
                else:
                    btn.remove_class("toggle-btn-active")
                    btn.add_class("toggle-btn")

        elif btn_id.startswith("concurrent-"):
            c_val = int(btn_id.replace("concurrent-", ""))
            self.concurrent_downloads = max(1, min(5, c_val))
            for c in [1, 2, 3, 4, 5]:
                btn = self.query_one(f"#concurrent-{c}", Button)
                if c == self.concurrent_downloads:
                    btn.remove_class("toggle-btn")
                    btn.add_class("toggle-btn-active")
                else:
                    btn.remove_class("toggle-btn-active")
                    btn.add_class("toggle-btn")

        elif btn_id.startswith("source-"):
            source = btn_id.replace("source-", "")
            if source in ("auto", "spotify", "ytmusic"):
                self.search_source = source
                for candidate in ("auto", "spotify", "ytmusic"):
                    btn = self.query_one(f"#source-{candidate}", Button)
                    if candidate == source:
                        btn.remove_class("toggle-btn")
                        btn.add_class("toggle-btn-active")
                    else:
                        btn.remove_class("toggle-btn-active")
                        btn.add_class("toggle-btn")

        elif btn_id == "toggle-fill-tags":
            self.fill_missing_metadata = not self.fill_missing_metadata
            btn = self.query_one("#toggle-fill-tags", Button)
            btn.label = f"FILL MISSING METADATA: {'ON' if self.fill_missing_metadata else 'OFF'}"
            self._update_toggle_style(btn, self.fill_missing_metadata)

        elif btn_id == "toggle-artwork":
            self.embed_cover = not self.embed_cover
            btn = self.query_one("#toggle-artwork", Button)
            btn.label = f"ARTWORK: {'ON' if self.embed_cover else 'OFF'}"
            self._update_toggle_style(btn, self.embed_cover)

        elif btn_id == "toggle-lyrics":
            self.fetch_lyrics = not self.fetch_lyrics
            btn = self.query_one("#toggle-lyrics", Button)
            btn.label = f"LYRICS: {'ON' if self.fetch_lyrics else 'OFF'}"
            self._update_toggle_style(btn, self.fetch_lyrics)
            self.query_one("#toggle-save-lrc", Button).disabled = not self.fetch_lyrics
            self.query_one("#toggle-romanize", Button).disabled = not self.fetch_lyrics

        elif btn_id == "toggle-romanize":
            self.romanize_lyrics = not self.romanize_lyrics
            btn = self.query_one("#toggle-romanize", Button)
            btn.label = f"ROMANIZE: {'ON' if self.romanize_lyrics else 'OFF'}"
            self._update_toggle_style(btn, self.romanize_lyrics)
            self._refresh_stream_lyric_text()

        elif btn_id == "toggle-save-lrc":
            self.save_lrc = not self.save_lrc
            btn = self.query_one("#toggle-save-lrc", Button)
            btn.label = f"SAVE LRC: {'ON' if self.save_lrc else 'OFF'}"
            self._update_toggle_style(btn, self.save_lrc)

        elif btn_id == "toggle-save-m3u":
            self.save_m3u = not self.save_m3u
            btn = self.query_one("#toggle-save-m3u", Button)
            btn.label = f"SAVE M3U: {'ON' if self.save_m3u else 'OFF'}"
            self._update_toggle_style(btn, self.save_m3u)

        elif btn_id == "toggle-overwrite":
            self.overwrite = not self.overwrite
            btn = self.query_one("#toggle-overwrite", Button)
            btn.label = f"OVERWRITE: {'ON' if self.overwrite else 'OFF'}"
            self._update_toggle_style(btn, self.overwrite)

        elif btn_id == "btn-save-settings":
            self.save_settings_from_ui()
        elif btn_id in {"btn-about-github", "btn-about-issues", "btn-about-releases"}:
            self._open_about_link(btn_id.removeprefix("btn-about-"))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "download-url-input":
            query = event.value.strip()
            if query:
                self.start_download_task(query)
        elif event.input.id == "live-search-input":
            query = event.value.strip()
            if query:
                self.execute_live_search(query)
        elif event.input.id == "stream-track-input":
            query = event.value.strip()
            if query:
                self.start_stream()
        elif event.input.id == "library-search-input":
            self.refresh_library_table(event.value.strip())
        elif event.input.id == "library-playlist-search":
            self._refresh_library_playlists(event.value.strip())

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "setting-output-dir":
            initial_output_dir = str(
                self.config.get("output_dir", get_default_music_dir())
            )
            if event.value != initial_output_dir:
                self._mark_settings_unsaved()
        elif event.input.id == "live-search-input":
            query = event.value.strip()
            if self.search_debounce_task:
                self.search_debounce_task.cancel()

            if len(query) >= 2:
                self._set_search_status(
                    "SEARCHING LOCAL LIBRARY AND CATALOG...", "busy"
                )
                self.search_debounce_task = asyncio.create_task(
                    self._debounced_search(query)
                )
            elif not query:
                table = self.query_one("#search-data-table", DataTable)
                table.clear()
                self.search_results_cache = []
                self._set_search_status(
                    "Search your local library and selected catalog",
                    "idle",
                )
            else:
                self._set_search_status("TYPE AT LEAST 2 CHARACTERS", "idle")
        elif event.input.id == "library-search-input":
            self.refresh_library_table(event.value.strip())
        elif event.input.id == "library-playlist-search":
            self._refresh_library_playlists(event.value.strip())


def run_interactive_tui() -> None:
    app = OpenAudioApp()
    app.run()


class OpenAudioTUI:
    @classmethod
    def start(cls) -> None:
        run_interactive_tui()
