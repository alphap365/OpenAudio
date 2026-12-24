"""Cooperative cancellation and pause token shared by jobs and providers."""

from __future__ import annotations

import asyncio
import time
from threading import Event

from openaudio.domain.errors import OperationCancelled

_POLL_INTERVAL = 0.01


class CancellationToken:
    """Combine cancellation and pause flags behind one small object.

    The underlying events are exposed for bridging with legacy
    ``DownloadOptions.cancel_event`` / ``DownloadOptions.pause_event`` fields.
    """

    def __init__(
        self,
        cancel_event: Event | None = None,
        pause_event: Event | None = None,
    ) -> None:
        self._cancel_event = cancel_event if cancel_event is not None else Event()
        self._pause_event = pause_event if pause_event is not None else Event()

    @classmethod
    def from_events(
        cls,
        cancel_event: Event | None = None,
        pause_event: Event | None = None,
    ) -> CancellationToken:
        return cls(cancel_event=cancel_event, pause_event=pause_event)

    @property
    def cancel_event(self) -> Event:
        return self._cancel_event

    @property
    def pause_event(self) -> Event:
        return self._pause_event

    @property
    def is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    @property
    def cancelled(self) -> bool:
        return self.is_cancelled

    @property
    def is_paused(self) -> bool:
        return self._pause_event.is_set()

    @property
    def paused(self) -> bool:
        return self.is_paused

    def cancel(self) -> None:
        self._cancel_event.set()
        self._pause_event.clear()

    def pause(self) -> None:
        if not self.is_cancelled:
            self._pause_event.set()

    def resume(self) -> None:
        self._pause_event.clear()

    def toggle_pause(self) -> bool:
        if self.is_paused:
            self.resume()
        else:
            self.pause()
        return self.is_paused

    def reset(self) -> None:
        self._cancel_event.clear()
        self._pause_event.clear()

    def raise_if_cancelled(self) -> None:
        if self.is_cancelled:
            raise OperationCancelled("Operation cancelled")

    check_cancelled = raise_if_cancelled
    checkpoint = raise_if_cancelled

    def wait(self, timeout: float | None = None) -> bool:
        """Block until cancelled or *timeout* expires; return cancellation state."""

        return self._cancel_event.wait(timeout)

    async def wait_async(self, timeout: float | None = None) -> bool:
        """Wait until cancelled without blocking the event loop."""

        if self.is_cancelled:
            return True
        deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
        while not self.is_cancelled:
            if deadline is not None and time.monotonic() >= deadline:
                return False
            await asyncio.sleep(_POLL_INTERVAL)
        return True

    async def wait_until_resumed(self, timeout: float | None = None) -> None:
        """Wait while paused, raising if cancellation arrives first."""

        self.raise_if_cancelled()
        if not self.is_paused:
            return
        deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
        while self.is_paused and not self.is_cancelled:
            if deadline is not None and time.monotonic() >= deadline:
                break
            await asyncio.sleep(_POLL_INTERVAL)
        self.raise_if_cancelled()
