"""Bounded asyncio job queue with retries, cancellation, and typed events."""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from time import monotonic
from typing import Any

from openaudio.app.cancellation import CancellationToken
from openaudio.app.events import TERMINAL_JOB_STATES, Event, JobEvent, JobState
from openaudio.domain.errors import OpenAudioError, OperationCancelled

logger = logging.getLogger(__name__)


def _is_async_callable(func: Callable[..., Any]) -> bool:
    return inspect.iscoroutinefunction(func) or inspect.iscoroutinefunction(
        func.__call__
    )


def _is_retryable(error: BaseException) -> bool:
    if isinstance(error, OpenAudioError):
        return bool(error.retryable)
    return True


@dataclass
class Job:
    """A unit of work tracked by a :class:`JobQueue`."""

    id: str
    name: str
    func: Callable[..., Any]
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] = field(default_factory=dict)
    token: CancellationToken = field(default_factory=CancellationToken)
    max_attempts: int = 1
    retry_delay: float = 0.0
    state: JobState = JobState.QUEUED
    attempts: int = 0
    result: Any = None
    error: BaseException | None = None
    created_at: float = field(default_factory=monotonic)
    started_at: float | None = None
    finished_at: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    _owner: JobQueue | None = field(default=None, repr=False, compare=False)
    _done_event: asyncio.Event | None = field(
        default=None, repr=False, compare=False
    )
    _done_flag: bool = field(default=False, repr=False, compare=False)

    @property
    def done(self) -> bool:
        return self._done_flag

    @property
    def succeeded(self) -> bool:
        return self.state == JobState.COMPLETED

    @property
    def cancelled(self) -> bool:
        return self.state in {JobState.CANCELLED, JobState.SKIPPED}

    def _get_done_event(self) -> asyncio.Event:
        if self._done_event is None:
            self._done_event = asyncio.Event()
            if self._done_flag:
                self._done_event.set()
        return self._done_event

    def _mark_done(self) -> None:
        self._done_flag = True
        if self._done_event is not None:
            self._done_event.set()

    async def wait(self) -> Any:
        """Wait for completion, returning the result or raising the job error."""

        if not self._done_flag and self._owner is not None:
            self._owner._ensure_started()
        await self._get_done_event().wait()
        if self.error is not None:
            raise self.error
        return self.result

    def __await__(self):
        return self.wait().__await__()


class JobQueue:
    """Run async or blocking jobs with bounded concurrency.

    Synchronous functions are executed in worker threads so they do not block
    the event loop. Jobs may be awaited directly; ``submit`` returns a ``Job``.
    """

    def __init__(
        self,
        *,
        max_concurrency: int = 2,
        max_attempts: int = 1,
        retry_delay: float = 0.0,
        event_sink: Callable[[Event], None] | None = None,
    ) -> None:
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be at least 1")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if retry_delay < 0:
            raise ValueError("retry_delay cannot be negative")
        self.max_concurrency = max_concurrency
        self.max_attempts = max_attempts
        self.retry_delay = retry_delay
        self._event_sink = event_sink
        self._listeners: list[Callable[[Event], None]] = []
        self._events: list[Event] = []
        self._jobs: dict[str, Job] = {}
        self._unstarted: deque[Job] = deque()
        self._queue: asyncio.Queue[Job | None] | None = None
        self._idle: asyncio.Event | None = None
        self._workers: list[asyncio.Task[None]] = []
        self._active = 0
        self._started = False
        self._closed = False
        self._next_id = 0

    @property
    def jobs(self) -> tuple[Job, ...]:
        return tuple(self._jobs.values())

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    @property
    def closed(self) -> bool:
        return self._closed

    def add_listener(self, listener: Callable[[Event], None]) -> None:
        if listener not in self._listeners:
            self._listeners.append(listener)

    def remove_listener(self, listener: Callable[[Event], None]) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _emit(self, event: Event) -> None:
        self._events.append(event)
        callbacks: list[Callable[[Event], None]] = []
        if self._event_sink is not None:
            callbacks.append(self._event_sink)
        callbacks.extend(self._listeners)
        for callback in callbacks:
            try:
                callback(event)
            except Exception:
                logger.warning("Job event listener failed", exc_info=True)

    def _ensure_started(self) -> None:
        if self._closed:
            raise RuntimeError("JobQueue is closed")
        if self._started:
            return
        self._queue = asyncio.Queue()
        self._idle = asyncio.Event()
        self._idle.set()
        while self._unstarted:
            job = self._unstarted.popleft()
            self._queue.put_nowait(job)
            self._idle.clear()
        self._workers = [
            asyncio.create_task(self._worker_loop(), name=f"openaudio-job-{i}")
            for i in range(self.max_concurrency)
        ]
        self._started = True

    async def start(self) -> None:
        self._ensure_started()

    def submit(
        self,
        func: Callable[..., Any],
        *args: Any,
        name: str | None = None,
        token: CancellationToken | None = None,
        max_attempts: int | None = None,
        retry_delay: float | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Job:
        if self._closed:
            raise RuntimeError("JobQueue is closed")
        attempts = self.max_attempts if max_attempts is None else max_attempts
        delay = self.retry_delay if retry_delay is None else retry_delay
        if attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if delay < 0:
            raise ValueError("retry_delay cannot be negative")
        self._next_id += 1
        job = Job(
            id=f"job-{self._next_id}",
            name=name or getattr(func, "__name__", "job"),
            func=func,
            args=tuple(args),
            kwargs=dict(kwargs),
            token=token if token is not None else CancellationToken(),
            max_attempts=attempts,
            retry_delay=delay,
            metadata=dict(metadata or {}),
            _owner=self,
        )
        self._jobs[job.id] = job
        self._emit(JobEvent(job_id=job.id, state=job.state, name=job.name))
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            self._unstarted.append(job)
            return job
        self._ensure_started()
        assert self._queue is not None and self._idle is not None
        self._idle.clear()
        self._queue.put_nowait(job)
        return job

    async def run(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        submission_keys = {
            "name",
            "token",
            "max_attempts",
            "retry_delay",
            "metadata",
        }
        options = {
            key: kwargs.pop(key) for key in list(kwargs) if key in submission_keys
        }
        job = self.submit(func, *args, **options, **kwargs)
        return await job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def _resolve_job(self, job_or_id: Job | str) -> Job | None:
        if isinstance(job_or_id, Job):
            return job_or_id
        return self._jobs.get(job_or_id)

    def _emit_job_event(
        self,
        job: Job,
        state: JobState | None = None,
        *,
        progress: float | None = None,
        message: str = "",
        error: BaseException | None = None,
    ) -> None:
        self._emit(
            JobEvent(
                job_id=job.id,
                state=state or job.state,
                name=job.name,
                attempt=job.attempts,
                progress=progress,
                message=message,
                error=error,
            )
        )

    def report(
        self,
        job_or_id: Job | str,
        *,
        progress: float | None = None,
        message: str = "",
    ) -> bool:
        job = self._resolve_job(job_or_id)
        if job is None or job.done:
            return False
        self._emit_job_event(job, progress=progress, message=message)
        return True

    def cancel(self, job_or_id: Job | str) -> bool:
        job = self._resolve_job(job_or_id)
        if job is None or job.done or job.state in TERMINAL_JOB_STATES:
            return False
        job.token.cancel()
        if job.state == JobState.QUEUED:
            self._finish_cancelled(job, skipped=True)
            return True
        if job.state == JobState.RUNNING:
            job.state = JobState.CANCELLING
            self._emit_job_event(job, message="Cancelling")
        return True

    def cancel_all(self) -> int:
        count = 0
        for job in list(self._jobs.values()):
            if (
                not job.done
                and job.state not in TERMINAL_JOB_STATES
                and self.cancel(job)
            ):
                count += 1
        return count

    def _finish_cancelled(self, job: Job, *, skipped: bool = False) -> None:
        now = monotonic()
        job.state = JobState.SKIPPED if skipped else JobState.CANCELLED
        job.error = OperationCancelled(
            "Job skipped before execution" if skipped else "Job cancelled"
        )
        job.finished_at = now
        job._mark_done()
        self._emit_job_event(job, message=str(job.error), error=job.error)

    async def _wait_delay(
        self, delay: float, token: CancellationToken
    ) -> None:
        token.raise_if_cancelled()
        await token.wait_until_resumed()
        if delay <= 0:
            return
        deadline = monotonic() + delay
        while True:
            token.raise_if_cancelled()
            await token.wait_until_resumed()
            remaining = deadline - monotonic()
            if remaining <= 0:
                return
            await asyncio.sleep(min(0.05, remaining))

    async def _invoke(self, job: Job) -> Any:
        if _is_async_callable(job.func):
            return await job.func(*job.args, **job.kwargs)
        result = await asyncio.to_thread(job.func, *job.args, **job.kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    async def _run_job(self, job: Job) -> None:
        if job.done or job.state in TERMINAL_JOB_STATES:
            return
        if job.token.is_cancelled:
            self._finish_cancelled(job, skipped=True)
            return
        job.started_at = monotonic()
        while job.attempts < job.max_attempts:
            if job.token.is_cancelled:
                if job.attempts == 0:
                    self._finish_cancelled(job, skipped=True)
                else:
                    self._finish_cancelled(job)
                return
            job.attempts += 1
            job.state = JobState.RUNNING
            self._emit_job_event(job)
            try:
                await job.token.wait_until_resumed()
                result = await self._invoke(job)
                job.token.raise_if_cancelled()
            except OperationCancelled as exc:
                job.state = JobState.CANCELLED
                job.error = exc
                job.finished_at = monotonic()
                job._mark_done()
                self._emit_job_event(job, error=exc, message=str(exc))
                return
            except Exception as exc:
                if job.token.is_cancelled:
                    if isinstance(exc, OperationCancelled):
                        error: BaseException = exc
                    else:
                        error = OperationCancelled("Job cancelled")
                    job.state = JobState.CANCELLED
                    job.error = error
                    job.finished_at = monotonic()
                    job._mark_done()
                    self._emit_job_event(job, error=error, message=str(error))
                    return
                can_retry = (
                    job.attempts < job.max_attempts and _is_retryable(exc)
                )
                if not can_retry:
                    job.state = JobState.FAILED
                    job.error = exc
                    job.finished_at = monotonic()
                    job._mark_done()
                    self._emit_job_event(job, error=exc, message=str(exc))
                    return
                job.state = JobState.QUEUED
                self._emit_job_event(
                    job,
                    message=f"Retrying after {type(exc).__name__}",
                    error=exc,
                )
                try:
                    await self._wait_delay(job.retry_delay, job.token)
                except OperationCancelled as cancel_exc:
                    job.state = JobState.CANCELLED
                    job.error = cancel_exc
                    job.finished_at = monotonic()
                    job._mark_done()
                    self._emit_job_event(
                        job, error=cancel_exc, message=str(cancel_exc)
                    )
                    return
            else:
                job.result = result
                job.error = None
                job.state = JobState.COMPLETED
                job.finished_at = monotonic()
                job._mark_done()
                self._emit_job_event(job)
                return

    async def _worker_loop(self) -> None:
        assert self._queue is not None
        while True:
            job = await self._queue.get()
            if job is None:
                self._queue.task_done()
                return
            self._active += 1
            assert self._idle is not None
            self._idle.clear()
            try:
                await self._run_job(job)
            finally:
                self._active -= 1
                self._queue.task_done()
                if (
                    self._queue.empty()
                    and self._active == 0
                    and not self._unstarted
                ):
                    self._idle.set()

    async def join(self) -> None:
        """Wait until all submitted jobs reach a terminal state."""

        self._ensure_started()
        assert self._idle is not None
        if self._unstarted or self._active or (
            self._queue is not None and not self._queue.empty()
        ):
            self._idle.clear()
        await self._idle.wait()

    async def close(self, *, cancel_pending: bool = False) -> None:
        if self._closed:
            return
        if cancel_pending:
            self.cancel_all()
        await self.join()
        self._closed = True
        if not self._started or self._queue is None:
            self._closed = True
            return
        for _ in self._workers:
            self._queue.put_nowait(None)
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()

    async def __aenter__(self) -> JobQueue:
        self._ensure_started()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close(cancel_pending=exc_type is not None)
