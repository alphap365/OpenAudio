"""Interactive Textual interface.

The implementation is split by responsibility: ``app`` owns the shell and tab
dispatch, ``stream``/``search``/``download``/``settings`` hold tab behaviour,
and ``widgets``/``styles``/``artwork`` provide shared UI pieces.

Names that were previously imported from ``openaudio.ui.tui`` (the old
single-module layout) are re-exported here for compatibility.
"""

from openaudio.core.config import CONFIG_FILE
from openaudio.domain.models import DownloadOptions, TrackMetadata
from openaudio.download.pipeline import DownloadPipeline

from .app import OpenAudioApp, OpenAudioTUI, run_interactive_tui
from .widgets import (
    ActionDialog,
    AlbumArt,
    DialogAction,
    FilenameConflictScreen,
    LyricLine,
    SeekBar,
)

__all__ = [
    "CONFIG_FILE",
    "ActionDialog",
    "AlbumArt",
    "DialogAction",
    "DownloadOptions",
    "DownloadPipeline",
    "FilenameConflictScreen",
    "LyricLine",
    "OpenAudioApp",
    "OpenAudioTUI",
    "SeekBar",
    "TrackMetadata",
    "run_interactive_tui",
]
