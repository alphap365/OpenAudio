"""Typed application events and job states."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from openaudio.domain.errors import OpenAudioError
from openaudio.domain.models import TrackStatus


class JobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


TERMINAL_JOB_STATES = frozenset(
    {
        JobState.COMPLETED,
        JobState.FAILED,
        JobState.SKIPPED,
        JobState.CANCELLED,
    }
)


@dataclass(frozen=True, slots=True)
class Event:
    """Base class for typed events emitted by application services."""


@dataclass(frozen=True, slots=True)
class JobEvent(Event):
    """A lifecycle or progress transition for a queued job."""

    job_id: str
    state: JobState
    name: str = ""
    attempt: int = 0
    progress: float | None = None
    message: str = ""
    error: BaseException | None = None


@dataclass(frozen=True, slots=True)
class TrackProgress(Event):
    """Structured replacement for callback-based track progress updates."""

    job_id: str
    track_id: int
    status: TrackStatus
    percent: float | None = None
    speed: str | None = None
    eta: str | None = None
    error: OpenAudioError | None = None
