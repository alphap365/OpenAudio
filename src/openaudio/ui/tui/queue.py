"""Playback queue state for the Stream tab."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import random
from typing import List, Optional, Sequence

from openaudio.core.models import TrackMetadata

REPEAT_MODES = ("off", "all", "one")


@dataclass(frozen=True)
class QueueEntry:
    track: TrackMetadata
    path: Optional[Path] = None
    library_id: Optional[int] = None
    query: Optional[str] = None


class PlaybackQueue:
    """Ordered playback queue with shuffle, repeat and history-safe stepping."""

    def __init__(self) -> None:
        self.entries: List[QueueEntry] = []
        self.index: int = -1
        self.source_label: str = ""
        self.shuffle: bool = False
        self.repeat: str = "off"
        self._order: List[int] = []
        self._random = random.Random()

    @property
    def current(self) -> Optional[QueueEntry]:
        if 0 <= self.index < len(self.entries):
            return self.entries[self.index]
        return None

    def __len__(self) -> int:
        return len(self.entries)

    def _position(self) -> int:
        if self.index in self._order:
            return self._order.index(self.index)
        return -1

    def _rebuild_order(self, keep_current_first: bool = False) -> None:
        indices = list(range(len(self.entries)))
        if not self.shuffle:
            self._order = indices
            return
        if keep_current_first and 0 <= self.index < len(self.entries):
            others = [index for index in indices if index != self.index]
            self._random.shuffle(others)
            self._order = [self.index] + others
            return
        self._random.shuffle(indices)
        self._order = indices

    def set_entries(
        self,
        entries: Sequence[QueueEntry],
        start_index: int = 0,
        source_label: str = "",
    ) -> None:
        self.entries = list(entries)
        self.source_label = source_label
        if self.entries and 0 <= start_index < len(self.entries):
            self.index = start_index
        else:
            self.index = 0 if self.entries else -1
        self._rebuild_order(keep_current_first=True)

    def append(self, entries: Sequence[QueueEntry]) -> None:
        if not entries:
            return
        addition = list(entries)
        start = len(self.entries)
        self.entries.extend(addition)
        new_indices = list(range(start, len(self.entries)))
        if self.shuffle:
            self._random.shuffle(new_indices)
        self._order.extend(new_indices)

    def clear(self) -> None:
        self.entries = []
        self.index = -1
        self.source_label = ""
        self._order = []

    def next_index(self, *, auto: bool = False) -> Optional[int]:
        if not self.entries:
            return None
        if self.index < 0:
            return self._order[0] if self._order else 0
        if auto and self.repeat == "one":
            return self.index
        position = self._position()
        if position >= 0 and position + 1 < len(self._order):
            return self._order[position + 1]
        if self.repeat == "all" and self._order:
            return self._order[0]
        return None

    def previous_index(self) -> Optional[int]:
        if not self.entries or self.index < 0:
            return None
        position = self._position()
        if position > 0:
            return self._order[position - 1]
        if self.repeat == "all" and self._order:
            return self._order[-1]
        return None

    def toggle_shuffle(self) -> bool:
        self.shuffle = not self.shuffle
        self._rebuild_order(keep_current_first=True)
        return self.shuffle

    def cycle_repeat(self) -> str:
        current = self.repeat if self.repeat in REPEAT_MODES else "off"
        self.repeat = REPEAT_MODES[(REPEAT_MODES.index(current) + 1) % len(REPEAT_MODES)]
        return self.repeat

    def remove(self, index: int) -> Optional[QueueEntry]:
        if not 0 <= index < len(self.entries):
            return None
        removed = self.entries[index]
        was_current = index == self.index
        old_position = self._position() if was_current else -1
        self.entries.pop(index)
        new_order: List[int] = []
        for order_index in self._order:
            if order_index == index:
                continue
            new_order.append(order_index - 1 if order_index > index else order_index)
        self._order = new_order
        if not self.entries:
            self.index = -1
            self._order = []
        elif was_current:
            if 0 <= old_position < len(self._order):
                self.index = self._order[old_position]
            elif self._order:
                self.index = self._order[-1]
            else:
                self.index = -1
        elif index < self.index:
            self.index -= 1
        return removed
