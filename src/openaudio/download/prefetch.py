"""Bounded background prefetch for candidate stream URLs."""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from typing import Any

from openaudio.download.downloader import DownloadCancelled

Resolver = Callable[..., tuple[str, dict[str, str]]]

_PENDING = object()
_MISSING = object()


class CandidatePrefetcher:
    """Resolve a bounded queue of candidate URLs on a background worker.

    Prefetched stream URLs populate the shared stream URL cache through the
    injected resolver (normally :meth:`AudioStreamer.resolve_candidate`), so
    the caller can pick them up later without blocking the event loop or
    duplicating extraction work. Cancellation and pause follow the same event
    conventions as :class:`~openaudio.download.downloader.AudioDownloader`.
    """

    def __init__(
        self,
        resolver: Resolver | None = None,
        *,
        max_pending: int = 2,
        cancel_event: threading.Event | None = None,
        pause_event: threading.Event | None = None,
        poll_interval: float = 0.05,
    ) -> None:
        if resolver is None:
            from openaudio.core.streaming import AudioStreamer

            resolver = AudioStreamer.resolve_candidate
        self._resolver = resolver
        self._max_pending = max(1, int(max_pending))
        self._cancel_event = cancel_event
        self._pause_event = pause_event
        self._poll_interval = max(0.005, float(poll_interval))
        self._queue: queue.Queue[tuple[str, Any] | None] = queue.Queue(
            maxsize=self._max_pending
        )
        self._condition = threading.Condition()
        self._submitted: set[str] = set()
        self._results: dict[str, tuple[Any, Any]] = {}
        self._stopped = False
        self._worker = threading.Thread(
            target=self._run, name="openaudio-prefetch", daemon=True
        )
        self._worker.start()

    @property
    def pending_count(self) -> int:
        with self._condition:
            return sum(1 for state in self._results.values() if state[0] is _PENDING)

    @property
    def max_pending(self) -> int:
        return self._max_pending

    @property
    def stopped(self) -> bool:
        return self._stopped

    def _cancelled(self) -> bool:
        return self._cancel_event is not None and self._cancel_event.is_set()

    def submit(self, candidate_url: str, *, cookie_file: Any = None) -> bool:
        """Queue *candidate_url* without blocking. Returns False when already
        submitted or when the bounded queue is full."""

        if not candidate_url or self._stopped:
            return False
        with self._condition:
            if candidate_url in self._submitted:
                return False
            pending = sum(
                1 for state, _payload in self._results.values() if state is _PENDING
            )
            if pending >= self._max_pending:
                return False
            self._submitted.add(candidate_url)
            self._results[candidate_url] = (_PENDING, None)
        try:
            self._queue.put_nowait((candidate_url, cookie_file))
        except queue.Full:
            with self._condition:
                self._submitted.discard(candidate_url)
                self._results.pop(candidate_url, None)
            return False
        return True

    def is_ready(self, candidate_url: str) -> bool:
        with self._condition:
            entry = self._results.get(candidate_url)
            return entry is not None and entry[0] is not _PENDING

    def is_pending(self, candidate_url: str) -> bool:
        with self._condition:
            entry = self._results.get(candidate_url)
            return entry is not None and entry[0] is _PENDING

    def wait(
        self, candidate_url: str, timeout: float | None = None
    ) -> tuple[str, dict[str, str]] | None:
        """Wait for *candidate_url*; return its result or raise its error.

        Returns ``None`` when the URL was never submitted or the timeout
        expired before the worker finished.
        """

        deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
        with self._condition:
            entry = self._results.get(candidate_url)
            if entry is None:
                return None
            while entry[0] is _PENDING:
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return None
                    self._condition.wait(remaining)
                else:
                    self._condition.wait()
                entry = self._results.get(candidate_url)
                if entry is None:
                    return None
        _state, payload = entry
        if isinstance(payload, BaseException):
            raise payload
        return payload

    def discard(self, candidate_url: str) -> None:
        with self._condition:
            self._results.pop(candidate_url, None)
            self._submitted.discard(candidate_url)

    def _run(self) -> None:
        try:
            while True:
                item = self._queue.get()
                if item is None:
                    return
                candidate_url, cookie_file = item
                if self._wait_until_runnable():
                    self._finish(
                        candidate_url,
                        error=DownloadCancelled("Prefetch cancelled by user"),
                    )
                    continue
                try:
                    if cookie_file is not None:
                        result = self._resolver(candidate_url, cookie_file=cookie_file)
                    else:
                        result = self._resolver(candidate_url)
                except BaseException as exc:  # surface to the waiting caller
                    self._finish(candidate_url, error=exc)
                else:
                    self._finish(candidate_url, result=result)
        except Exception:  # pragma: no cover - worker guard
            return

    def _wait_until_runnable(self) -> bool:
        """Wait out pauses; return True when cancelled."""

        while True:
            if self._cancelled() or self._stopped:
                return True
            if self._pause_event is None or not self._pause_event.is_set():
                return False
            time.sleep(self._poll_interval)

    def _finish(
        self,
        candidate_url: str,
        *,
        result: Any = None,
        error: BaseException | None = None,
    ) -> None:
        with self._condition:
            if error is not None:
                self._results[candidate_url] = (False, error)
            else:
                self._results[candidate_url] = (True, result)
            self._condition.notify_all()

    def close(self, *, wait: bool = True, timeout: float | None = None) -> None:
        if not self._stopped:
            self._stopped = True
            with self._condition:
                for url, (state, _payload) in list(self._results.items()):
                    if state is _PENDING:
                        self._results[url] = (
                            False,
                            DownloadCancelled("Prefetch closed"),
                        )
                self._condition.notify_all()
            try:
                self._queue.put_nowait(None)
            except queue.Full:
                # Drain one slot so the stop sentinel is always delivered.
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._queue.put_nowait(None)
                except queue.Full:  # pragma: no cover - defensive
                    pass
        if wait and self._worker.is_alive():
            self._worker.join(timeout=timeout)

    def __enter__(self) -> CandidatePrefetcher:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close(wait=True)


__all__ = ["CandidatePrefetcher"]
