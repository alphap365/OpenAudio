from __future__ import annotations

import asyncio

import pytest

from openaudio.app import (
    CancellationToken,
    Event,
    JobEvent,
    JobQueue,
    JobState,
)
from openaudio.domain.errors import (
    ConfigurationError,
    NetworkError,
    OperationCancelled,
)


def test_job_queue_runs_async_and_blocking_jobs_and_emits_events():
    async def scenario():
        events: list[Event] = []

        async def add(left: int, right: int) -> int:
            return left + right

        def blocking(value: int) -> int:
            return value * 2

        async with JobQueue(
            max_concurrency=2, event_sink=events.append
        ) as queue:
            async_job = queue.submit(add, 2, 3, name="add")
            sync_job = queue.submit(blocking, 7, name="blocking")
            assert await async_job == 5
            assert await sync_job == 14
            await queue.join()

        assert async_job.state == JobState.COMPLETED
        assert async_job.succeeded is True
        assert async_job.done is True
        assert async_job.result == 5
        assert async_job.attempts == 1
        assert async_job.started_at is not None
        assert async_job.finished_at is not None
        assert async_job.started_at <= async_job.finished_at
        assert sync_job.result == 14
        assert sync_job.state == JobState.COMPLETED
        assert queue.closed is True
        assert all(isinstance(event, JobEvent) for event in events)
        assert any(
            isinstance(event, JobEvent)
            and event.job_id == async_job.id
            and event.state == JobState.COMPLETED
            for event in events
        )
        assert tuple(queue.events) == tuple(events)

    asyncio.run(scenario())


def test_job_queue_bounds_concurrency_and_preserves_submission_order():
    async def scenario():
        active = 0
        peak = 0
        order: list[int] = []

        async def work(index: int) -> int:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            order.append(index)
            await asyncio.sleep(0.01)
            active -= 1
            return index

        async with JobQueue(max_concurrency=2) as queue:
            jobs = [queue.submit(work, index) for index in range(6)]
            results = await asyncio.gather(*(job.wait() for job in jobs))

        assert results == list(range(6))
        assert peak == 2
        assert sorted(order) == list(range(6))

    asyncio.run(scenario())


def test_job_queue_retries_retryable_errors_until_success():
    async def scenario():
        attempts = 0
        events: list[Event] = []

        async def flaky() -> str:
            nonlocal attempts
            attempts += 1
            if attempts < 3:
                raise NetworkError("temporary failure")
            return "ok"

        async with JobQueue(
            max_attempts=3, retry_delay=0, event_sink=events.append
        ) as queue:
            job = queue.submit(flaky, name="flaky")
            assert await job == "ok"

        assert attempts == 3
        assert job.attempts == 3
        assert job.state == JobState.COMPLETED
        retry_events = [
            event
            for event in events
            if isinstance(event, JobEvent)
            and event.message.startswith("Retrying")
        ]
        assert len(retry_events) == 2
        assert all(event.error is not None for event in retry_events)

    asyncio.run(scenario())


def test_job_queue_stops_retrying_non_retryable_domain_errors():
    async def scenario():
        attempts = 0

        async def rejected() -> None:
            nonlocal attempts
            attempts += 1
            raise ConfigurationError("bad setting")

        async with JobQueue(max_attempts=3, retry_delay=0) as queue:
            job = queue.submit(rejected)
            with pytest.raises(ConfigurationError, match="bad setting"):
                await job

        assert attempts == 1
        assert job.state == JobState.FAILED
        assert isinstance(job.error, ConfigurationError)

    asyncio.run(scenario())


def test_job_queue_fails_after_exhausting_retries():
    async def scenario():
        attempts = 0

        async def down() -> None:
            nonlocal attempts
            attempts += 1
            raise NetworkError("still down")

        async with JobQueue(max_attempts=2, retry_delay=0) as queue:
            job = queue.submit(down)
            with pytest.raises(NetworkError, match="still down"):
                await job.wait()

        assert attempts == 2
        assert job.state == JobState.FAILED
        assert job.attempts == 2

    asyncio.run(scenario())


def test_job_queue_cancels_queued_job_before_it_starts():
    async def scenario():
        started = asyncio.Event()
        release = asyncio.Event()

        async def first() -> str:
            started.set()
            await release.wait()
            return "first"

        async def second() -> str:
            return "second"

        async with JobQueue(max_concurrency=1) as queue:
            first_job = queue.submit(first)
            await asyncio.wait_for(started.wait(), timeout=1)
            queued_job = queue.submit(second)
            assert queue.cancel(queued_job) is True
            assert queued_job.state == JobState.SKIPPED
            assert queued_job.cancelled is True
            with pytest.raises(OperationCancelled, match="skipped"):
                await queued_job
            assert queue.cancel(queued_job) is False

            release.set()
            assert await first_job == "first"

    asyncio.run(scenario())


def test_job_queue_cancels_running_job_with_token():
    async def scenario():
        running_started = asyncio.Event()
        token = CancellationToken()

        async def cancellable() -> str:
            running_started.set()
            while True:
                token.raise_if_cancelled()
                await asyncio.sleep(0.005)

        async with JobQueue(max_concurrency=1) as queue:
            running_job = queue.submit(cancellable, token=token)
            await asyncio.wait_for(running_started.wait(), timeout=1)
            assert queue.cancel(running_job) is True
            with pytest.raises(OperationCancelled, match="cancelled"):
                await asyncio.wait_for(running_job.wait(), timeout=1)
            assert running_job.state == JobState.CANCELLED
            assert running_job.cancelled is True
            assert queue.cancel(running_job) is False

    asyncio.run(scenario())


def test_job_queue_pause_and_report_emit_progress_for_job():
    async def scenario():
        token = CancellationToken()
        events: list[Event] = []
        token.pause()

        async def work() -> str:
            return "done"

        queue = JobQueue(event_sink=events.append)
        job = queue.submit(work, token=token, metadata={"source": "test"})
        await asyncio.sleep(0.02)
        assert job.done is False
        assert queue.report(job, progress=0.5, message="working") is True
        assert job.metadata == {"source": "test"}
        token.resume()
        assert await job == "done"
        assert queue.report(job, progress=1.0) is False

        await queue.close()
        progress_events = [
            event
            for event in events
            if isinstance(event, JobEvent) and event.progress == 0.5
        ]
        assert len(progress_events) == 1
        assert progress_events[0].message == "working"

    asyncio.run(scenario())


def test_job_queue_listeners_errors_and_closed_state():
    async def scenario():
        queue = JobQueue()

        def broken_listener(event: Event) -> None:
            raise RuntimeError("listener failed")

        seen: list[Event] = []
        queue.add_listener(broken_listener)
        queue.add_listener(seen.append)
        assert await queue.run(lambda: 42, name="answer") == 42
        assert len(seen) == 3
        queue.remove_listener(broken_listener)
        queue.remove_listener(broken_listener)
        await queue.close()
        assert queue.closed is True
        with pytest.raises(RuntimeError, match="closed"):
            queue.submit(lambda: None)
        with pytest.raises(RuntimeError, match="closed"):
            await queue.run(lambda: 1)

    asyncio.run(scenario())


def test_job_queue_validates_configuration_and_submission_options():
    with pytest.raises(ValueError, match="max_concurrency"):
        JobQueue(max_concurrency=0)
    with pytest.raises(ValueError, match="max_attempts"):
        JobQueue(max_attempts=0)
    with pytest.raises(ValueError, match="retry_delay"):
        JobQueue(retry_delay=-1)

    async def scenario():
        queue = JobQueue()
        with pytest.raises(ValueError, match="max_attempts"):
            queue.submit(lambda: None, max_attempts=0)
        with pytest.raises(ValueError, match="retry_delay"):
            queue.submit(lambda: None, retry_delay=-1)
        await queue.close()

    asyncio.run(scenario())
