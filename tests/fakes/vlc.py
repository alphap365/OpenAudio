"""In-memory replacement for the ``vlc`` module used by streaming code."""

from __future__ import annotations

from enum import IntEnum
from typing import Any


class FakeVLCState(IntEnum):
    NothingSpecial = 0
    Opening = 1
    Buffering = 2
    Playing = 3
    Paused = 4
    Stopped = 5
    Ended = 6
    Error = 7


class FakeMedia:
    def __init__(self, location: str) -> None:
        self.location = location
        self.options: list[str] = []
        self.released = False

    def add_option(self, option: str) -> None:
        self.options.append(str(option))

    def release(self) -> None:
        self.released = True


class FakeMediaPlayer:
    def __init__(
        self,
        *,
        duration_ms: int = 180_000,
        seekable: bool = True,
        fail_play: bool = False,
        end_after_polls: int | None = None,
    ) -> None:
        self.duration_ms = duration_ms
        self.seekable = seekable
        self.fail_play = fail_play
        self.end_after_polls = end_after_polls
        self.media: FakeMedia | None = None
        self.state = FakeVLCState.NothingSpecial
        self.time_ms = 0
        self.paused = False
        self.stopped = False
        self.released = False
        self.play_calls = 0
        self.state_polls = 0
        self.seek_calls: list[int] = []

    def set_media(self, media: FakeMedia) -> None:
        self.media = media

    def play(self) -> int:
        self.play_calls += 1
        if self.fail_play:
            self.state = FakeVLCState.Error
            return -1
        self.state = FakeVLCState.Playing
        return 0

    def stop(self) -> None:
        self.stopped = True
        self.state = FakeVLCState.Stopped

    def set_pause(self, paused: int) -> None:
        self.paused = bool(paused)
        if self.paused:
            self.state = FakeVLCState.Paused
        elif self.state == FakeVLCState.Paused:
            self.state = FakeVLCState.Playing

    def get_state(self) -> FakeVLCState:
        self.state_polls += 1
        if (
            self.end_after_polls is not None
            and self.state == FakeVLCState.Playing
            and self.state_polls > self.end_after_polls
        ):
            self.state = FakeVLCState.Ended
            self.time_ms = self.duration_ms
        return self.state

    def get_time(self) -> int:
        return self.time_ms

    def get_length(self) -> int:
        return self.duration_ms

    def is_seekable(self) -> bool:
        return self.seekable

    def set_time(self, time_ms: int) -> int:
        if not self.seekable:
            return -1
        self.time_ms = int(time_ms)
        self.seek_calls.append(self.time_ms)
        return 0

    def release(self) -> None:
        self.released = True


class FakeVLCInstance:
    def __init__(
        self,
        vlc: "FakeVLC",
        args: tuple[Any, ...],
        *,
        duration_ms: int,
        seekable: bool,
        fail_play: bool,
        end_after_polls: int | None,
    ) -> None:
        self.vlc = vlc
        self.args = args
        self.released = False
        self.media_players: list[FakeMediaPlayer] = []
        self.media_items: list[FakeMedia] = []
        self._player_options = {
            "duration_ms": duration_ms,
            "seekable": seekable,
            "fail_play": fail_play,
            "end_after_polls": end_after_polls,
        }

    def media_player_new(self) -> FakeMediaPlayer:
        player = FakeMediaPlayer(**self._player_options)
        self.media_players.append(player)
        return player

    def media_new(self, location: str) -> FakeMedia:
        media = FakeMedia(str(location))
        self.media_items.append(media)
        return media

    def release(self) -> None:
        self.released = True


class FakeVLC:
    """Module-like fake exposing ``State`` and ``Instance``."""

    State = FakeVLCState

    def __init__(
        self,
        *,
        duration_ms: int = 180_000,
        seekable: bool = True,
        fail_play: bool = False,
        end_after_polls: int | None = None,
    ) -> None:
        self.duration_ms = duration_ms
        self.seekable = seekable
        self.fail_play = fail_play
        self.end_after_polls = end_after_polls
        self.instances: list[FakeVLCInstance] = []

    def Instance(self, *args: Any) -> FakeVLCInstance:  # noqa: N802 - matches vlc API
        instance = FakeVLCInstance(
            self,
            args,
            duration_ms=self.duration_ms,
            seekable=self.seekable,
            fail_play=self.fail_play,
            end_after_polls=self.end_after_polls,
        )
        self.instances.append(instance)
        return instance

    @property
    def last_player(self) -> FakeMediaPlayer | None:
        if not self.instances or not self.instances[-1].media_players:
            return None
        return self.instances[-1].media_players[-1]

    @property
    def last_media(self) -> FakeMedia | None:
        if not self.instances or not self.instances[-1].media_items:
            return None
        return self.instances[-1].media_items[-1]
