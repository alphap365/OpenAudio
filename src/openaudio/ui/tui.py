import asyncio
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import threading
from pathlib import Path
from time import monotonic
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from rich.text import Text
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Center, Horizontal, Vertical, VerticalScroll
from textual.events import MouseDown, Resize
from textual.message import Message
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    ProgressBar,
    Static,
)

from openaudio import __version__
from openaudio.core.config import (
    CONFIG_FILE,
    get_download_options,
    load_config,
    save_config,
)
from openaudio.core.lyrics import LyricsFetcher
from openaudio.core.models import DownloadProgress, PlaylistInfo, TrackMetadata, TrackStatus
from openaudio.core.pipeline import DownloadPipeline
from openaudio.core.romanize import romanize_text
from openaudio.core.sequencer import FilenameCollisionCoordinator
from openaudio.core.streaming import AudioStreamer, VLCStreamSession
from openaudio.utils.formatting import format_duration
from openaudio.utils.system import (
    get_default_music_dir,
)

BANNER_BLOCK = """
 ▒█████   ██▓███  ▓█████  ███▄    █  ▄▄▄       █    ██ ▓█████▄  ██▓ ▒█████  
▒██▒  ██▒▓██░  ██▒▓█   ▀  ██ ▀█   █ ▒████▄     ██  ▓██▒▒██▀ ██▌▓██▒▒██▒  ██▒
▒██░  ██▒▓██░ ██▓▒▒███   ▓██  ▀█ ██▒▒██  ▀█▄  ▓██  ▒██░░██   █▌▒██▒▒██░  ██▒
▒██   ██░▒██▄█▓▒ ▒▒▓█  ▄ ▓██▒  ▐▌██▒░██▄▄▄▄██ ▓▓█  ░██░░▓█▄   ▌░██░▒██   ██░
░ ████▓▒░▒██▒ ░  ░░▒████▒▒██░   ▓██░ ▓█   ▓██▒▒▒█████▓ ░▒████▓ ░██░░ ████▓▒░
░ ▒░▒░▒░ ▒▓▒░ ░  ░░░ ▒░ ░░ ▒░   ▒ ▒  ▒▒   ▓▒█░░▒▓▒ ▒ ▒  ▒▒▓  ▒ ░▓  ░ ▒░▒░▒░ 
  ░ ▒ ▒░ ░▒ ░      ░ ░  ░░ ░░   ░ ▒░  ▒   ▒▒ ░░░▒░ ░ ░  ░ ▒  ▒  ▒ ░  ░ ▒ ▒░ 
░ ░ ░ ▒  ░░          ░      ░   ░ ░   ░   ▒    ░░░ ░ ░  ░ ░  ░  ▒ ░░ ░ ░ ▒  
    ░ ░              ░  ░         ░       ░  ░   ░        ░     ░      ░ ░  
                                                        ░                   
"""


class SeekBar(Widget):
    BINDINGS = [
        Binding("left", "seek_backward", "", show=False),
        Binding("right", "seek_forward", "", show=False),
    ]
    can_focus = True

    class SeekRequested(Message):
        def __init__(self, seconds: float) -> None:
            super().__init__()
            self.seconds = seconds

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.current_seconds = 0.0
        self.duration_seconds = 0.0

    def render(self) -> Text:
        width = max(1, self.size.width)
        if self.duration_seconds <= 0:
            return Text("─" * width, style="#555555")

        position = round(
            min(1.0, max(0.0, self.current_seconds / self.duration_seconds))
            * (width - 1)
        )
        cells = ["─"] * width
        for index in range(position):
            cells[index] = "━"
        cells[position] = "●"
        bar = Text("".join(cells), style="#555555")
        if position:
            bar.stylize("#ffffff", 0, position)
        bar.stylize("bold #ffffff", position, position + 1)
        return bar

    def update_playback(self, current_ms: int, duration_ms: int) -> None:
        self.current_seconds = max(0, current_ms) / 1000
        self.duration_seconds = max(0, duration_ms) / 1000
        self.refresh()

    def on_mouse_down(self, event: MouseDown) -> None:
        self.focus()
        if event.button == 1:
            self._seek_to_x(event.x)
            event.stop()

    def action_seek_backward(self) -> None:
        self._request_seek(self.current_seconds - 5)

    def action_seek_forward(self) -> None:
        self._request_seek(self.current_seconds + 5)

    def _seek_to_x(self, x: int) -> None:
        if self.duration_seconds <= 0:
            return
        fraction = min(1.0, max(0.0, x / max(1, self.size.width - 1)))
        self._request_seek(fraction * self.duration_seconds)

    def _request_seek(self, seconds: float) -> None:
        if self.duration_seconds <= 0:
            return
        target = min(self.duration_seconds, max(0.0, seconds))
        self.post_message(self.SeekRequested(target))


@dataclass(frozen=True)
class DialogAction:
    value: str
    label: str


class ActionDialog(ModalScreen[Optional[str]]):
    CSS = """
    .action-dialog-screen {
        align: center middle;
        background: #000000 80%;
    }

    .action-dialog {
        width: 70;
        max-width: 90%;
        height: auto;
        border: solid #ffffff;
        background: #000000;
        padding: 1 2;
    }

    .dialog-title {
        width: 100%;
        text-style: bold;
        text-align: center;
        margin-bottom: 1;
    }

    .dialog-message {
        width: 100%;
        text-align: center;
        margin-bottom: 1;
    }

    .dialog-actions {
        align: center middle;
        width: 100%;
        height: 3;
    }

    .dialog-action-button {
        width: 1fr;
        min-width: 12;
        margin: 0 1;
    }
    """

    BINDINGS = [Binding("escape", "cancel", "Cancel", show=False)]

    def __init__(
        self,
        title: str,
        message: str,
        actions: Sequence[DialogAction],
        cancel_value: Optional[str] = None,
    ) -> None:
        if not actions:
            raise ValueError("An action dialog requires at least one action")
        action_values = [action.value for action in actions]
        if len(set(action_values)) != len(action_values):
            raise ValueError("Dialog action values must be unique")
        if cancel_value is not None and cancel_value not in action_values:
            raise ValueError("The cancel value must match a dialog action")

        super().__init__(classes="action-dialog-screen")
        self.title_text = title
        self.message = message
        self.actions = tuple(actions)
        self.cancel_value = cancel_value
        self._button_actions = {
            f"dialog-action-{index}": action.value
            for index, action in enumerate(self.actions)
        }

    def compose(self) -> ComposeResult:
        with Vertical(classes="action-dialog"):
            yield Static(Text(self.title_text), classes="dialog-title")
            yield Static(Text(self.message), classes="dialog-message")
            with Horizontal(classes="dialog-actions"):
                for index, action in enumerate(self.actions):
                    yield Button(
                        action.label.upper(),
                        id=f"dialog-action-{index}",
                        classes="dialog-action-button",
                    )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = self._button_actions.get(event.button.id)
        if action is not None:
            self.dismiss(action)

    def action_cancel(self) -> None:
        if self.cancel_value is not None:
            self.dismiss(self.cancel_value)


class FilenameConflictScreen(ActionDialog):
    def __init__(self, path_name: str, allow_replace: bool) -> None:
        actions = [
            DialogAction("skip", "Skip"),
            DialogAction("duplicate", "Duplicate"),
        ]
        if allow_replace:
            actions.append(DialogAction("replace", "Replace"))
        super().__init__(
            title="Filename conflict",
            message=f"'{path_name}' is already in use.\nChoose what to do:",
            actions=actions,
            cancel_value="skip",
        )


class OpenAudioApp(App):

    TITLE = f"OPENAUDIO v{__version__}"
    SUB_TITLE = ""

    CSS = """
    Screen {
        background: #000000;
        color: #ffffff;
        align: center top;
        overflow-x: auto;
    }

    Header {
        background: #000000;
        color: #ffffff;
        text-style: bold;
        border-bottom: solid #333333;
        height: 1;
    }

    Footer {
        background: #000000;
        color: #666666;
        border-top: solid #333333;
        height: 1;
    }

    
    .top-tab-bar {
        align: center middle;
        height: 5;
        min-height: 5;
        max-height: 5;
        width: 100%;
        padding: 0 1;
        background: #000000;
        border-bottom: solid #333333;
    }

    .tab-btn {
        width: 1fr;
        max-width: 30;
        min-width: 0;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 0 1;
        padding: 0 1;
        background: #000000;
        color: #737373;
        border: solid #333333;
        text-style: bold;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .tab-btn:hover {
        border: solid #737373;
        color: #ffffff;
        background: #111111;
    }

    .tab-btn:focus {
        border: solid #ffffff;
        color: #ffffff;
        background: #222222;
    }

    .tab-btn-active {
        width: 1fr;
        max-width: 30;
        min-width: 0;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 0 1;
        padding: 0 1;
        background: #ffffff;
        color: #000000;
        border: solid #ffffff;
        text-style: bold;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .tab-btn-active:hover {
        background: #d4d4d4;
        border: solid #ffffff;
        color: #000000;
    }

    .tab-btn-active:focus {
        background: #ffffff;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    
    .tab-pane-view {
        align: center top;
        width: 100%;
        height: 1fr;
        padding: 1 2 2 2;
        overflow-y: auto;
    }

    .banner-text {
        text-align: center;
        color: #ffffff;
        text-style: bold;
        margin-top: 1;
        margin-bottom: 2;
        width: auto;
        height: auto;
    }

    .section-header {
        text-align: center;
        color: #ffffff;
        text-style: bold;
        margin-top: 0;
        margin-bottom: 2;
        width: 100%;
    }

    .center-input {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        width: 78;
        text-align: center;
        margin-top: 1;
        margin-bottom: 1;
    }

    .center-input:focus {
        border: solid #ffffff;
        background: #0a0a0a;
    }

    .settings-input {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        width: 1fr;
        max-width: 70;
        text-align: center;
        margin-top: 0;
        margin-bottom: 1;
    }

    .settings-input:focus {
        border: solid #ffffff;
        background: #0a0a0a;
    }

    
    .btn-row {
        align: center middle;
        width: 100%;
        height: 4;
        margin: 1 0;
    }

    .btn-primary {
        border: solid #ffffff;
        background: #ffffff;
        color: #000000;
        margin: 0 2;
        padding: 0 2;
        text-style: bold;
        min-width: 22;
        text-align: center;
    }

    .btn-primary:hover {
        background: #d4d4d4;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    .btn-primary:focus {
        background: #ffffff;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    .btn-secondary {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        margin: 0 2;
        padding: 0 2;
        text-style: bold;
        min-width: 16;
        text-align: center;
    }

    .btn-secondary:hover {
        border: solid #666666;
        background: #111111;
        color: #ffffff;
    }

    .btn-secondary:focus {
        border: solid #ffffff;
        color: #ffffff;
        background: #222222;
    }

    
    .monitor-card {
        border: solid #ffffff;
        background: #000000;
        padding: 1 3;
        width: 1fr;
        max-width: 78;
        height: auto;
        margin: 1 0;
        align: center middle;
    }

    .monitor-top {
        align: center middle;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .activity-indicator {
        color: #7dd3fc;
        text-style: bold;
        text-align: left;
        width: 1fr;
    }

    .monitor-counter {
        color: #8a8a8a;
        text-align: right;
        width: auto;
    }

    .monitor-header {
        color: #ffffff;
        text-style: bold;
        text-align: center;
        width: 100%;
        margin-bottom: 0;
    }

    .monitor-track {
        color: #ffffff;
        text-align: center;
        width: 100%;
        margin-bottom: 1;
    }

    .monitor-metrics {
        color: #888888;
        text-align: center;
        width: 100%;
        margin-top: 1;
    }

    .monitor-bar {
        margin: 0 0 1 0;
        width: 1fr;
    }

    .progress-row {
        align: center middle;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .progress-label {
        color: #8a8a8a;
        width: 9;
        text-align: left;
    }

    .progress-percent {
        color: #ffffff;
        text-style: bold;
        width: 6;
        text-align: right;
    }

    .progress-meta {
        align: center middle;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .meta-item {
        color: #8a8a8a;
        width: 1fr;
        text-align: center;
    }

    .batch-label {
        color: #8a8a8a;
        text-align: center;
        width: 100%;
        margin-bottom: 0;
    }

    
    .search-table {
        border: solid #333333;
        background: #000000;
        width: 1fr;
        max-width: 78;
        height: 1fr;
        min-height: 3;
        max-height: 14;
    }

    .search-table-container {
        width: 100%;
        height: 1fr;
        min-height: 3;
        max-height: 14;
        margin: 1 0;
    }

    .search-table:focus {
        border: solid #ffffff;
    }

    .search-status {
        text-align: center;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }

    .search-status-idle {
        color: #666666;
    }

    .search-status-busy {
        color: #fbbf24;
        text-style: bold;
    }

    .search-status-ok {
        color: #4ade80;
    }

    .search-status-error {
        color: #f87171;
    }

    .search-actions {
        align: center middle;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 0;
    }

    .search-actions Button {
        width: auto;
        min-width: 8;
        margin: 0 1;
        padding: 0 1;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .compact-ui .search-actions Button {
        min-width: 0;
        padding: 0;
    }

    .stream-card {
        border: solid #333333;
        background: #000000;
        padding: 1 2;
        width: 1fr;
        max-width: 78;
        /* The card is its own scroll viewport so its border stays on screen
           when the lyrics expand on a short terminal. If the card grew with
           its content, the pane would scroll it and cut the frame open. */
        height: auto;
        max-height: 100%;
        margin: 0 0 1 0;
        scrollbar-size-vertical: 1;
    }

    .stream-input {
        border: solid #333333;
        background: #000000;
        color: #ffffff;
        width: 1fr;
        max-width: 72;
        margin: 1 0;
    }

    .stream-row {
        align: center middle;
        width: 100%;
        height: 4;
        margin: 1 0;
    }

    .stream-action {
        width: 1fr;
        min-width: 8;
        margin: 0 1;
        padding: 0 1;
        text-style: bold;
    }

    .stream-seek-bar {
        width: 100%;
        height: 1;
        margin: 1 0 0 0;
    }

    .stream-seek-bar:focus {
        text-style: bold;
    }

    .stream-time {
        width: 100%;
        color: #8a8a8a;
        text-align: center;
    }

    .stream-status {
        width: 100%;
        text-align: center;
        margin-top: 1;
    }

    .stream-status-idle {
        color: #666666;
    }

    .stream-status-busy {
        color: #fbbf24;
        text-style: bold;
    }

    .stream-status-ok {
        color: #4ade80;
    }

    .stream-status-error {
        color: #f87171;
    }

    .stream-lyrics-preview {
        width: 100%;
        height: 3;
        min-height: 3;
        max-height: 3;
        margin: 1 0 0 0;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .stream-lyrics-toggle {
        width: 100%;
        height: 1;
        min-height: 1;
        max-height: 1;
        padding: 0;
        margin: 1 0 0 0;
        border: none;
        background: transparent;
        color: #8a8a8a;
        text-style: none;
    }

    .stream-lyrics-toggle:hover,
    .stream-lyrics-toggle:focus {
        border: none;
        background: transparent;
        color: #ffffff;
        text-style: bold;
    }

    .stream-lyrics-full {
        width: 100%;
        height: auto;
        min-height: 3;
        max-height: 14;
        margin: 1 0 0 0;
        padding: 0;
        background: #000000;
        border-top: solid #1a1a1a;
        scrollbar-size-vertical: 1;
    }

    .lyric-line {
        width: 100%;
        height: auto;
        padding: 0 1;
        color: #5c5c5c;
        text-align: center;
    }

    .lyric-line-active {
        color: #ffffff;
        text-style: bold;
    }

    .settings-card {
        border: solid #333333;
        background: #000000;
        padding: 0 2;
        width: 1fr;
        max-width: 78;
        height: auto;
        margin: 0 0 1 0;
        align: center middle;
    }

    .settings-subheader {
        color: #ffffff;
        text-style: bold;
        text-align: center;
        width: 100%;
        margin-top: 1;
        margin-bottom: 1;
    }

    .settings-help {
        color: #8a8a8a;
        text-align: center;
        width: 100%;
        margin-top: 1;
        margin-bottom: 0;
    }

    .toggle-row {
        align: center middle;
        width: 100%;
        height: 4;
        margin-bottom: 1;
    }

    .toggle-btn {
        border: solid #333333;
        background: #000000;
        color: #737373;
        margin: 0 1;
        padding: 0 1;
        text-style: bold;
        min-width: 12;
        width: 1fr;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .toggle-btn:hover {
        border: solid #666666;
        color: #ffffff;
    }

    .toggle-btn:focus {
        border: solid #ffffff;
        color: #ffffff;
        background: #222222;
    }

    .toggle-btn-active {
        border: solid #ffffff;
        background: #ffffff;
        color: #000000;
        margin: 0 1;
        padding: 0 1;
        text-style: bold;
        min-width: 12;
        width: 1fr;
        text-align: center;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }

    .toggle-btn-active:hover {
        background: #d4d4d4;
        color: #000000;
    }

    .toggle-btn-active:focus {
        background: #ffffff;
        border: solid #ffffff;
        color: #000000;
        text-style: bold;
    }

    .toggle-row Button {
        min-width: 0;
        margin: 0 1;
        padding: 0;
    }

    .compact-ui .toggle-row Button {
        margin: 0;
    }

    .settings-status {
        color: #4ade80;
        text-align: center;
        width: 100%;
        text-style: bold;
        margin-top: 1;
    }

    .settings-status-pending {
        color: #fbbf24;
    }

    .settings-status-error {
        color: #f87171;
    }

    #section-bitrate {
        height: auto;
        width: 100%;
    }

    .hidden {
        display: none;
    }

    ProgressBar {
        margin: 0;
    }

    Bar > .bar--bar {
        color: #ffffff;
        background: #222222;
    }

    Bar > .bar--complete {
        color: #ffffff;
    }
    """

    BINDINGS = [
        Binding("1", "switch_tab('download')", "[ 1: Download ]", show=True),
        Binding("2", "switch_tab('search')", "[ 2: Search ]", show=True),
        Binding("3", "switch_tab('stream')", "[ 3: Stream ]", show=True),
        Binding("4", "switch_tab('settings')", "[ 4: Settings ]", show=True),
        Binding("f1", "switch_tab('download')", "", show=False),
        Binding("f2", "switch_tab('search')", "", show=False),
        Binding("f3", "switch_tab('stream')", "", show=False),
        Binding("f4", "switch_tab('settings')", "", show=False),
        Binding("tab", "next_tab", "", show=False),
        Binding("ctrl+c", "quit_app", "[ Ctrl+C: Quit ]", show=True),
    ]

    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.download_options = get_download_options()
        self.is_downloading = False
        self.active_tab = "download"
        self.stream_session: Optional[VLCStreamSession] = None
        self.is_stream_loading = False
        self._stream_generation = 0
        self._stream_timer = None
        self._stream_lyrics: List[Tuple[float, str]] = []
        self._stream_lyric_times: List[float] = []
        self._stream_lyric_index = -1
        self._stream_lyric_widgets: List[Static] = []
        self._stream_lyrics_expanded = False
        self.search_debounce_task: Optional[asyncio.Task] = None
        self.search_results_cache: List[dict] = []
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
        self.overwrite = self.config.get("overwrite", False)
        self.fill_missing_metadata = self.config.get("fill_missing_metadata", True)
        self.search_source = str(self.config.get("search_source", "auto")).lower()
        if self.search_source not in ("auto", "spotify", "ytmusic"):
            self.search_source = "auto"
        self.active_search_source = self.search_source
        try:
            self.concurrent_downloads = max(1, min(5, int(self.config.get("concurrent_downloads", 3))))
        except Exception:
            self.concurrent_downloads = 3

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Horizontal(classes="top-tab-bar"):
            yield Button("DOWNLOAD", id="tab-btn-download", classes="tab-btn-active")
            yield Button("SEARCH", id="tab-btn-search", classes="tab-btn")
            yield Button("STREAM", id="tab-btn-stream", classes="tab-btn")
            yield Button("SETTINGS", id="tab-btn-settings", classes="tab-btn")

        with Vertical(id="pane-download", classes="tab-pane-view"):
            with Center():
                yield Static(Text(BANNER_BLOCK, no_wrap=True), classes="banner-text")

            with Center():
                yield Input(
                    placeholder="Enter Spotify or YouTube link, or type song name...",
                    id="download-url-input",
                    classes="center-input",
                )

            with Horizontal(classes="btn-row"):
                yield Button("DOWNLOAD", id="btn-start-download", classes="btn-primary")
                yield Button("CLEAR", id="btn-clear-input", classes="btn-secondary")

            with Center():
                with Vertical(id="download-monitor", classes="monitor-card hidden"):
                    with Horizontal(classes="monitor-top"):
                        yield Label("● READY", id="activity-indicator", classes="activity-indicator")
                        yield Label("", id="monitor-counter", classes="monitor-counter")
                    yield Label("DOWNLOADING", id="monitor-title", classes="monitor-header")
                    yield Label("", id="track-info-label", classes="monitor-track")
                    with Horizontal(classes="progress-row"):
                        yield Label("TRACK", classes="progress-label")
                        yield ProgressBar(total=100, show_eta=False, id="track-progress", classes="monitor-bar")
                        yield Label("0%", id="track-percent", classes="progress-percent")
                    with Horizontal(classes="progress-meta"):
                        yield Label("", id="track-speed", classes="meta-item")
                        yield Label("", id="track-eta", classes="meta-item")
                    with Horizontal(classes="progress-row"):
                        yield Label("PLAYLIST", classes="progress-label")
                        yield ProgressBar(total=100, show_eta=False, id="batch-progress", classes="monitor-bar")
                        yield Label("0%", id="batch-percent", classes="progress-percent")
                    yield Label("0 / 0 tracks", id="batch-label", classes="batch-label")
                    yield Label("", id="metrics-label", classes="monitor-metrics")

        with Vertical(id="pane-search", classes="tab-pane-view hidden"):
            yield Label("LIVE MUSIC SEARCH & DISCOVERY", classes="section-header")

            with Center():
                yield Input(
                    placeholder="Search music live as you type...",
                    id="live-search-input",
                    classes="center-input",
                )

            yield Label(
                "Start typing to search the selected catalog",
                id="search-status",
                classes="search-status search-status-idle",
            )

            with Center(classes="search-table-container"):
                yield DataTable(id="search-data-table", classes="search-table", zebra_stripes=True)

            with Horizontal(classes="btn-row search-actions"):
                yield Button("DOWNLOAD", id="btn-download-search-selected", classes="btn-primary")
                yield Button("STREAM", id="btn-stream-search-selected", classes="btn-primary")
                yield Button("CLEAR", id="btn-clear-search", classes="btn-secondary")

        with Vertical(id="pane-stream", classes="tab-pane-view hidden"):
            with VerticalScroll(classes="stream-card"):
                yield Label("STREAM A TRACK", classes="section-header")
                yield Input(
                    placeholder="Enter a song query or single-track URL...",
                    id="stream-track-input",
                    classes="stream-input",
                )
                with Horizontal(classes="stream-row"):
                    yield Button("PLAY", id="btn-stream-play", classes="stream-action btn-primary")
                    yield Button("PAUSE", id="btn-stream-pause", classes="stream-action btn-secondary", disabled=True)
                    yield Button("STOP", id="btn-stream-stop", classes="stream-action btn-secondary", disabled=True)
                yield Label("", id="stream-track-label", classes="monitor-track")
                yield SeekBar(
                    id="stream-seek-bar",
                    classes="stream-seek-bar",
                    disabled=True,
                )
                yield Label("00:00 / 00:00", id="stream-time-label", classes="stream-time")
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
                    "Click the timeline or focus it and use ← / → to seek",
                    id="stream-status",
                    classes="stream-status stream-status-idle",
                )

        with Vertical(id="pane-settings", classes="tab-pane-view hidden"):
            with Center():
                with Vertical(classes="settings-card"):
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
                                cls_name = "toggle-btn-active" if is_act else "toggle-btn"
                                yield Button(br, id=f"br-{br}", classes=cls_name)

                    yield Label("CONCURRENT DOWNLOADS (1-5 SONGS)", classes="settings-subheader")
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

                    fill_cls = "toggle-btn-active" if self.fill_missing_metadata else "toggle-btn"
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
                        value=str(self.config.get("output_dir", get_default_music_dir())),
                        id="setting-output-dir",
                        classes="settings-input",
                    )

                    yield Label("OPTIONS", classes="settings-subheader")
                    with Horizontal(classes="toggle-row"):
                        art_cls = "toggle-btn-active" if self.embed_cover else "toggle-btn"
                        yield Button(f"ARTWORK: {'ON' if self.embed_cover else 'OFF'}", id="toggle-artwork", classes=art_cls)

                        lyr_cls = "toggle-btn-active" if self.fetch_lyrics else "toggle-btn"
                        yield Button(f"LYRICS: {'ON' if self.fetch_lyrics else 'OFF'}", id="toggle-lyrics", classes=lyr_cls)

                        rom_cls = "toggle-btn-active" if self.romanize_lyrics else "toggle-btn"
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

                        ovr_cls = "toggle-btn-active" if self.overwrite else "toggle-btn"
                        yield Button(f"OVERWRITE: {'ON' if self.overwrite else 'OFF'}", id="toggle-overwrite", classes=ovr_cls)

                    yield Label(
                        "Synced LRC export requires lyrics to be enabled. "
                        "Romanize converts non-Latin lyrics (Indic, Arabic, "
                        "Cyrillic, Korean, CJK, and more) to Latin letters.",
                        classes="settings-help",
                    )

                    with Horizontal(classes="btn-row"):
                        yield Button("SAVE SETTINGS", id="btn-save-settings", classes="btn-primary")

                    yield Label("", id="settings-status-label", classes="settings-status")

        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#search-data-table", DataTable)
        table.cursor_type = "row"
        table.add_column("NO", width=4)
        table.add_column("TITLE", width=24)
        table.add_column("ARTIST", width=14)
        table.add_column("DURATION", width=10)
        table.add_column("SOURCE", width=8)
        self._update_compact_layout(self.size.width)
        self.set_interval(0.12, self._animate_activity)

    def on_resize(self, event: Resize) -> None:
        self._update_compact_layout(event.size.width)

    def _update_compact_layout(self, width: int) -> None:
        if width < 56:
            self.add_class("compact-ui")
        else:
            self.remove_class("compact-ui")

    def _set_activity(self, status: str) -> None:
        self._activity_status = status
        self._render_activity()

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

    def _set_search_status(self, message: str, tone: str = "idle") -> None:
        try:
            label = self.query_one("#search-status", Label)
        except Exception:
            return
        for candidate in ("idle", "busy", "ok", "error"):
            label.remove_class(f"search-status-{candidate}")
        label.add_class(f"search-status-{tone}")
        label.update(message)

    def _set_settings_status(
        self, message: str, tone: str = "success", clear_after: Optional[float] = None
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

    def _mark_settings_unsaved(self) -> None:
        self.query_one("#settings-status-label", Label).tooltip = None
        self._set_settings_status("UNSAVED CHANGES", "pending")

    def _clear_settings_status(self) -> None:
        label = self.query_one("#settings-status-label", Label)
        label.remove_class("settings-status-pending")
        label.remove_class("settings-status-error")
        label.update("")
        self._settings_status_timer = None

    def action_switch_tab(self, tab_name: str) -> None:
        self.active_tab = tab_name

        p_dl = self.query_one("#pane-download", Vertical)
        p_sr = self.query_one("#pane-search", Vertical)
        p_sm = self.query_one("#pane-stream", Vertical)
        p_st = self.query_one("#pane-settings", Vertical)

        b_dl = self.query_one("#tab-btn-download", Button)
        b_sr = self.query_one("#tab-btn-search", Button)
        b_sm = self.query_one("#tab-btn-stream", Button)
        b_st = self.query_one("#tab-btn-settings", Button)

        for p, b in [
            (p_dl, b_dl),
            (p_sr, b_sr),
            (p_sm, b_sm),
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
        elif tab_name == "settings":
            p_st.remove_class("hidden")
            b_st.remove_class("tab-btn")
            b_st.add_class("tab-btn-active")

    def action_next_tab(self) -> None:
        order = ["download", "search", "stream", "settings"]
        idx = order.index(self.active_tab)
        next_idx = (idx + 1) % len(order)
        self.action_switch_tab(order[next_idx])

    def action_quit_app(self) -> None:
        self.stop_stream(update_ui=False)
        self.exit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        btn_id = event.button.id
        if not btn_id:
            return
        if btn_id.startswith(("fmt-", "br-", "concurrent-", "source-")) or btn_id in {
            "toggle-fill-tags",
            "toggle-artwork",
            "toggle-lyrics",
            "toggle-save-lrc",
            "toggle-overwrite",
        }:
            self._mark_settings_unsaved()

        if btn_id == "tab-btn-download":
            self.action_switch_tab("download")
        elif btn_id == "tab-btn-search":
            self.action_switch_tab("search")
        elif btn_id == "tab-btn-stream":
            self.action_switch_tab("stream")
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
                "Start typing to search the selected catalog", "idle"
            )
            input_w.focus()
        elif btn_id == "btn-stream-play":
            self.start_stream()
        elif btn_id == "btn-stream-pause":
            self.toggle_stream_pause()
        elif btn_id == "btn-stream-stop":
            self.stop_stream()
        elif btn_id == "btn-stream-lyrics-toggle":
            self._toggle_stream_lyrics_expanded()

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
            btn.label = (
                f"FILL MISSING METADATA: {'ON' if self.fill_missing_metadata else 'OFF'}"
            )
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
            self.query_one("#toggle-save-lrc", Button).disabled = (
                not self.fetch_lyrics
            )
            self.query_one("#toggle-romanize", Button).disabled = (
                not self.fetch_lyrics
            )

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

        elif btn_id == "toggle-overwrite":
            self.overwrite = not self.overwrite
            btn = self.query_one("#toggle-overwrite", Button)
            btn.label = f"OVERWRITE: {'ON' if self.overwrite else 'OFF'}"
            self._update_toggle_style(btn, self.overwrite)

        elif btn_id == "btn-save-settings":
            self.save_settings_from_ui()

    def _update_toggle_style(self, btn: Button, is_active: bool) -> None:
        if is_active:
            btn.remove_class("toggle-btn")
            btn.add_class("toggle-btn-active")
        else:
            btn.remove_class("toggle-btn-active")
            btn.add_class("toggle-btn")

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

    def _set_stream_status(self, message: str, tone: str = "idle") -> None:
        label = self.query_one("#stream-status", Label)
        for candidate in ("idle", "busy", "ok", "error"):
            label.remove_class(f"stream-status-{candidate}")
        label.add_class(f"stream-status-{tone}")
        label.update(message)

    def start_stream(self, track: Optional[TrackMetadata] = None) -> None:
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

        self._stream_generation += 1
        generation = self._stream_generation
        self.is_stream_loading = True
        self._set_stream_status("RESOLVING TRACK AND STARTING PLAYER...", "busy")
        self.query_one("#btn-stream-play", Button).disabled = True
        self.query_one("#btn-stream-pause", Button).disabled = True
        self.query_one("#btn-stream-stop", Button).disabled = False
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
        self.run_stream_worker(query, generation, track)

    @work(thread=True)
    def run_stream_worker(
        self, query: str, generation: int, track: Optional[TrackMetadata] = None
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
        self, session: VLCStreamSession, track: TrackMetadata, generation: int
    ) -> None:
        if generation != self._stream_generation:
            session.close()
            return

        self.stream_session = session
        self.is_stream_loading = False
        self.query_one("#stream-track-label", Label).update(
            f"{track.artist_str} - {track.title}"
        )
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
        if self.fetch_lyrics:
            self.load_stream_lyrics(track, generation)

    @work(thread=True, group="stream-lyrics", exclusive=True)
    def load_stream_lyrics(self, track: TrackMetadata, generation: int) -> None:
        try:
            plain_lyrics, synced_lyrics = LyricsFetcher.fetch_lyrics(track)
            lines = LyricsFetcher.parse_lrc(synced_lyrics)
        except Exception:
            plain_lyrics, lines = None, []
        self.app.call_from_thread(
            self._on_stream_lyrics_ready, lines, plain_lyrics, generation
        )

    def _on_stream_lyrics_ready(
        self,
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
        self, lines: List[Tuple[float, str]], generation: int
    ) -> None:
        full = self.query_one("#stream-lyrics-full", VerticalScroll)
        await full.remove_children()
        if generation != self._stream_generation or lines is not self._stream_lyrics:
            return

        widgets = [
            Static(
                self._display_lyric_text(text) or " ",
                classes="lyric-line",
                markup=False,
            )
            for _, text in lines
        ]
        await full.mount_all(widgets)
        if generation != self._stream_generation or lines is not self._stream_lyrics:
            return
        self._stream_lyric_widgets = widgets
        if 0 <= self._stream_lyric_index < len(widgets):
            widgets[self._stream_lyric_index].add_class("lyric-line-active")
        if self._stream_lyrics_expanded:
            self._scroll_full_lyrics_to_current(force=True)

    def _display_lyric_text(self, text: str) -> str:
        if self.romanize_lyrics:
            return romanize_text(text)
        return text

    def _refresh_stream_lyric_text(self) -> None:
        widgets = self._stream_lyric_widgets
        for widget, (_, text) in zip(widgets, self._stream_lyrics):
            widget.update(self._display_lyric_text(text) or " ")
        self._refresh_stream_lyrics(force=True)

    def _refresh_stream_lyrics(
        self, current_seconds: Optional[float] = None, force: bool = False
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

    def _scroll_full_lyrics_to_current(self, force: bool = False) -> None:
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

    def _toggle_stream_lyrics_expanded(self) -> None:
        if not self._stream_lyrics:
            return
        self._set_stream_lyrics_expanded(not self._stream_lyrics_expanded)

    def _reveal_lyrics_preview(self) -> None:
        toggle = self.query_one("#btn-stream-lyrics-toggle", Button)
        if not toggle.has_class("hidden"):
            toggle.scroll_visible(animate=False)
            return
        preview = self.query_one("#stream-lyrics-preview", Label)
        if not preview.has_class("hidden"):
            preview.scroll_visible(animate=False)

    def _set_stream_lyrics_expanded(self, expanded: bool) -> None:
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

    def _reveal_full_lyrics(self) -> None:
        self._scroll_full_lyrics_to_current(force=True)
        card = self.query_one(".stream-card")
        toggle = self.query_one("#btn-stream-lyrics-toggle", Button)
        # Anchor the sheet to the HIDE button so the toggle stays reachable and
        # the sheet gets the rest of the card instead of being pushed off-screen.
        card.scroll_to_widget(toggle, top=True, animate=False)

    def _scroll_stream_card_to_top(self) -> None:
        card = self.query_one(".stream-card")
        card.scroll_to(y=0, animate=False)

    def _reset_stream_lyrics(self) -> None:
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

    def _on_stream_error(self, message: str, generation: int) -> None:
        if generation != self._stream_generation:
            return
        self.is_stream_loading = False
        self.query_one("#btn-stream-play", Button).disabled = False
        self.query_one("#btn-stream-pause", Button).disabled = True
        self.query_one("#btn-stream-stop", Button).disabled = True
        self.query_one("#stream-seek-bar", SeekBar).disabled = True
        self._set_stream_status(f"ERROR: {message}", "error")

    def toggle_stream_pause(self) -> None:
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

    def on_seek_bar_seek_requested(self, event: SeekBar.SeekRequested) -> None:
        self._seek_stream_to(event.seconds)

    def _seek_stream_to(self, seconds: float) -> None:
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

    def stop_stream(self, update_ui: bool = True) -> None:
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

    def _refresh_stream_progress(self) -> None:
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

    def _finish_stream(self, message: str, tone: str) -> None:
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

    def on_unmount(self) -> None:
        self.stop_stream(update_ui=False)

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
                self._set_search_status("SEARCHING CATALOG...", "busy")
                self.search_debounce_task = asyncio.create_task(self._debounced_search(query))
            elif not query:
                table = self.query_one("#search-data-table", DataTable)
                table.clear()
                self.search_results_cache = []
                self._set_search_status(
                    "Start typing to search the selected catalog",
                    "idle",
                )
            else:
                self._set_search_status("TYPE AT LEAST 2 CHARACTERS", "idle")

    async def _debounced_search(self, query: str) -> None:
        try:
            await asyncio.sleep(0.25)
            self.execute_live_search(query)
        except asyncio.CancelledError:
            pass

    @work(thread=True)
    def execute_live_search(self, query: str) -> None:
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

    def _on_search_error(self, message: str) -> None:
        table = self.query_one("#search-data-table", DataTable)
        table.clear()
        self.search_results_cache = []
        self._set_search_status(f"SEARCH FAILED: {message}", "error")

    def _update_search_table(self, results: List[dict]) -> None:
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

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        self._set_search_status("SELECTED - USE AN ACTION BUTTON", "idle")

    def stream_selected_search_track(self) -> None:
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

    def download_selected_search_track(self) -> None:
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

    def save_settings_from_ui(self) -> None:
        out_val = self.query_one("#setting-output-dir", Input).value.strip()

        config_to_save = dict(self.config)
        config_to_save["format"] = self.selected_format
        config_to_save["bitrate"] = self.selected_bitrate
        config_to_save["output_dir"] = out_val or str(get_default_music_dir())
        config_to_save["embed_cover"] = self.embed_cover
        config_to_save["fetch_lyrics"] = self.fetch_lyrics
        config_to_save["romanize_lyrics"] = self.romanize_lyrics
        config_to_save["save_lrc"] = self.save_lrc
        config_to_save["overwrite"] = self.overwrite
        config_to_save["concurrent_downloads"] = self.concurrent_downloads
        config_to_save["fill_missing_metadata"] = self.fill_missing_metadata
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

    def start_download_task(
        self, query_or_url: str, playlist_info: Optional[PlaylistInfo] = None
    ) -> None:
        if self.is_downloading:
            return

        self.is_downloading = True

        monitor = self.query_one("#download-monitor", Vertical)
        monitor.remove_class("hidden")

        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        t_prog = self.query_one("#track-progress", ProgressBar)
        b_prog = self.query_one("#batch-progress", ProgressBar)

        self._set_activity("FETCHING METADATA")
        title_lbl.update("FETCHING METADATA")
        info_lbl.update(f"{query_or_url}")
        metrics_lbl.update("")
        self.query_one("#monitor-counter", Label).update("")
        self.query_one("#track-percent", Label).update("0%")
        self.query_one("#batch-percent", Label).update("0%")
        self.query_one("#track-speed", Label).update("")
        self.query_one("#track-eta", Label).update("")
        self.query_one("#batch-label", Label).update("Preparing queue...")
        self.query_one("#metrics-label", Label).tooltip = None
        t_prog.update(progress=0)
        b_prog.update(progress=0)

        self.run_download_worker(query_or_url, playlist_info)

    def push_dialog_from_thread(
        self,
        dialog: ActionDialog,
        callback: Callable[[Optional[str]], None],
    ) -> None:
        self.call_from_thread(self.push_screen, dialog, callback)

    @work(thread=True)
    def run_download_worker(
        self, query_or_url: str, playlist_info: Optional[PlaylistInfo] = None
    ) -> None:
        opts = self.download_options
        collision_coordinator = FilenameCollisionCoordinator()

        def prompt_filename_collision(path: Path, allow_replace: bool) -> str:
            response = threading.Event()
            result: Dict[str, str] = {}

            def on_resolved(action: Optional[str]) -> None:
                result["action"] = action or "skip"
                response.set()

            self.push_dialog_from_thread(
                FilenameConflictScreen(path.name, allow_replace),
                on_resolved,
            )
            response.wait()
            return result["action"]

        try:
            if playlist_info is None:
                playlist_info = DownloadPipeline.resolve_input(
                    query_or_url,
                    spotify_client_id=self.config.get("spotify_client_id", ""),
                    spotify_client_secret=self.config.get("spotify_client_secret", ""),
                    search_source=self.active_search_source,
                )

            total_tracks = len(playlist_info.tracks)
            folder_name = playlist_info.title if total_tracks > 1 else ""

            if not playlist_info.tracks:
                raise RuntimeError("No playable tracks were found for that link or search.")

            self.app.call_from_thread(self._on_metadata_resolved, playlist_info)

            concurrency = max(1, min(5, getattr(opts, "concurrent_downloads", 3)))

            success_count = 0
            skipped_count = 0
            failed_count = 0
            completed_count = 0
            active_tracks: Dict[int, DownloadProgress] = {}
            failures: List[str] = []
            active_lock = threading.Lock()
            last_ui_update = 0.0

            def make_callback(track_idx: int):
                def cb(p: DownloadProgress):
                    nonlocal last_ui_update
                    now = monotonic()
                    with active_lock:
                        active_tracks[track_idx] = p
                        act_count = len(active_tracks)
                        curr_done = completed_count
                        ongoing_tracks = [
                            (idx, progress)
                            for idx, progress in active_tracks.items()
                            if progress.status
                            not in (
                                TrackStatus.COMPLETED,
                                TrackStatus.SKIPPED,
                                TrackStatus.FAILED,
                            )
                        ]
                        display_progress = (
                            min(ongoing_tracks, key=lambda item: item[0])[1]
                            if ongoing_tracks
                            else p
                        )
                        should_update = (
                            p.status != TrackStatus.DOWNLOADING
                            or now - last_ui_update >= 0.2
                        )
                        if should_update:
                            last_ui_update = now
                            self.app.call_from_thread(
                                self._update_progress_ui,
                                display_progress,
                                act_count,
                                curr_done,
                            )
                return cb

            def download_one(item: tuple) -> bool:
                nonlocal success_count, skipped_count, failed_count, completed_count
                idx, track = item
                outcome = TrackStatus.FAILED
                last_status: Optional[TrackStatus] = None
                failure_message = ""
                update_progress = make_callback(idx)

                def progress_callback(progress: DownloadProgress) -> None:
                    nonlocal last_status, failure_message
                    last_status = progress.status
                    if progress.error_message:
                        failure_message = progress.error_message
                    update_progress(progress)

                try:
                    DownloadPipeline.process_track(
                        track,
                        opts,
                        folder_name=folder_name,
                        total_tracks=total_tracks,
                        index=idx,
                        progress_callback=progress_callback,
                        collision_coordinator=collision_coordinator,
                        collision_prompt=prompt_filename_collision,
                    )
                    if last_status in (TrackStatus.SKIPPED, TrackStatus.FAILED):
                        outcome = last_status
                    else:
                        outcome = TrackStatus.COMPLETED
                except Exception as exc:
                    failure_message = str(exc)
                    failure = DownloadProgress(
                        current_track_idx=idx,
                        total_tracks=total_tracks,
                        track_title=track.title,
                        status=TrackStatus.FAILED,
                        error_message=failure_message,
                    )
                    update_progress(failure)
                finally:
                    with active_lock:
                        active_tracks.pop(idx, None)
                        completed_count += 1
                        if outcome == TrackStatus.COMPLETED:
                            success_count += 1
                        elif outcome == TrackStatus.SKIPPED:
                            skipped_count += 1
                        else:
                            failed_count += 1
                            failures.append(
                                f"{track.title}: {failure_message or 'Unknown error'}"
                            )
                        curr_done = completed_count
                        active_count = len(active_tracks)
                    self.app.call_from_thread(
                        self._update_batch_progress,
                        curr_done,
                        total_tracks,
                        active_count,
                    )
                return outcome == TrackStatus.COMPLETED

            track_items = list(enumerate(playlist_info.tracks, 1))

            if total_tracks <= 1 or concurrency <= 1:
                for item in track_items:
                    download_one(item)
            else:
                with ThreadPoolExecutor(max_workers=concurrency) as executor:
                    list(executor.map(download_one, track_items))

            self.app.call_from_thread(
                self._on_download_complete,
                success_count,
                total_tracks,
                opts.output_dir,
                skipped_count,
                failed_count,
                failures,
            )

        except Exception as e:
            self.app.call_from_thread(self._on_download_error, str(e))
        finally:
            self.is_downloading = False

    def _on_metadata_resolved(self, playlist: PlaylistInfo) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        self._set_activity("MATCHING & DOWNLOADING")
        title_lbl.update(f"FOUND {len(playlist.tracks)} TRACK(S)")
        info_lbl.update(f"{playlist.title} - {playlist.author}")
        self.query_one("#monitor-counter", Label).update(
            f"0 / {len(playlist.tracks)}"
        )
        self._update_batch_progress(0, len(playlist.tracks))

    def _update_progress_ui(self, prog: DownloadProgress, active_count: int = 1, completed: int = 0) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        t_prog = self.query_one("#track-progress", ProgressBar)

        status_str = prog.status.value.upper()
        if active_count > 1 and prog.status in (
            TrackStatus.COMPLETED,
            TrackStatus.SKIPPED,
            TrackStatus.FAILED,
        ):
            status_str = "DOWNLOADING"
        self._set_activity(status_str)

        if active_count > 1:
            title_lbl.update(
                f"MULTI-DOWNLOAD [{completed}/{prog.total_tracks} DONE | {active_count} ACTIVE]"
            )
        elif prog.current_track_idx > 0 and prog.total_tracks > 0:
            title_lbl.update(f"TRACK [{prog.current_track_idx}/{prog.total_tracks}]")

        if prog.track_title:
            info_lbl.update(
                f"[{prog.current_track_idx}/{prog.total_tracks}] {prog.track_title}"
            )

        track_percent = max(0.0, min(100.0, prog.download_percent))
        self.query_one("#track-percent", Label).update(f"{track_percent:.0f}%")
        self.query_one("#track-speed", Label).update(prog.speed_str or "—")
        self.query_one("#track-eta", Label).update(
            f"ETA {prog.eta_str}" if prog.eta_str else ""
        )
        self.query_one("#monitor-counter", Label).update(
            f"{completed} / {prog.total_tracks}"
        )
        queued_count = max(0, prog.total_tracks - completed - active_count)
        self.query_one("#batch-label", Label).update(
            f"{completed} done - {active_count} active - {queued_count} queued"
        )

        metrics = []
        if active_count > 1:
            metrics.append(f"{active_count} active")
        if prog.speed_str:
            metrics.append(prog.speed_str)
        if prog.eta_str:
            metrics.append(f"ETA: {prog.eta_str}")
        metrics_lbl.update(" | ".join(metrics))

        t_prog.update(progress=track_percent)

    def _update_batch_progress(
        self, current: int, total: int, active_count: int = 0
    ) -> None:
        b_prog = self.query_one("#batch-progress", ProgressBar)
        if total > 0:
            pct = current / total * 100.0
            b_prog.update(progress=pct)
            self.query_one("#batch-percent", Label).update(f"{pct:.0f}%")
            queued_count = max(0, total - current - active_count)
            self.query_one("#batch-label", Label).update(
                f"{current} done - {active_count} active - {queued_count} queued"
            )

    def _on_download_complete(
        self,
        success: int,
        total: int,
        out_dir: Path,
        skipped: int = 0,
        failed: Optional[int] = None,
        failures: Optional[List[str]] = None,
    ) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        failed = max(0, total - success - skipped) if failed is None else failed
        self._update_batch_progress(total, total)
        if failed:
            if success or skipped:
                self._set_activity("PARTIAL")
                title_lbl.update("DOWNLOAD PARTIAL")
            else:
                self._set_activity("FAILED")
                title_lbl.update("DOWNLOAD FAILED")
            info_lbl.update(
                f"Saved: {success} / {total} tracks "
                f"({skipped} skipped, {failed} failed)"
            )
        elif skipped:
            self._set_activity("COMPLETE")
            title_lbl.update("DOWNLOAD COMPLETE")
            info_lbl.update(f"Saved: {success} / {total} tracks ({skipped} skipped)")
        else:
            self._set_activity("COMPLETE")
            title_lbl.update("DOWNLOAD COMPLETE")
            info_lbl.update(f"Saved: {success} / {total} tracks")
        metrics_lbl.update(f"Saved to: {out_dir}")
        failure_details = failures or []
        if failure_details:
            metrics_lbl.update(f"Saved to: {out_dir} (hover for failure details)")
            tooltip = "\n".join(failure_details[:5])
            if len(failure_details) > 5:
                tooltip += f"\n+ {len(failure_details) - 5} more"
            metrics_lbl.tooltip = tooltip
        else:
            metrics_lbl.tooltip = None
        self.query_one("#batch-label", Label).update(
            f"{success} saved - {skipped} skipped - {failed} failed"
        )

    def _on_download_error(self, err_msg: str) -> None:
        title_lbl = self.query_one("#monitor-title", Label)
        info_lbl = self.query_one("#track-info-label", Label)
        metrics_lbl = self.query_one("#metrics-label", Label)
        self._set_activity("FAILED")
        title_lbl.update("ERROR")
        info_lbl.update(f"{err_msg}")
        metrics_lbl.update("")

def run_interactive_tui() -> None:
    app = OpenAudioApp()
    app.run()

class OpenAudioTUI:

    @classmethod
    def start(cls) -> None:
        run_interactive_tui()
