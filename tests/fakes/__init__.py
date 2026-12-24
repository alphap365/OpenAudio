"""Fake boundary implementations shared by tests."""

from .catalog import FakeCatalogProvider
from .downloader import FakeDownloadCall, FakeDownloader
from .vlc import (
    FakeMedia,
    FakeMediaPlayer,
    FakeVLC,
    FakeVLCInstance,
    FakeVLCState,
)

__all__ = [
    "FakeCatalogProvider",
    "FakeDownloadCall",
    "FakeDownloader",
    "FakeMedia",
    "FakeMediaPlayer",
    "FakeVLC",
    "FakeVLCInstance",
    "FakeVLCState",
]
