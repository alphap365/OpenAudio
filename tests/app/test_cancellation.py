from __future__ import annotations

import asyncio
from threading import Event

import pytest

from openaudio.app import CancellationToken
from openaudio.domain.errors import OperationCancelled


def test_cancellation_token_cancel_pause_resume_and_reset():
    token = CancellationToken()

    assert token.is_cancelled is False
    assert token.cancelled is False
    assert token.is_paused is False
    token.pause()
    assert token.is_paused is True
    assert token.toggle_pause() is False
    assert token.toggle_pause() is True
    token.resume()
    assert token.is_paused is False

    token.pause()
    token.cancel()
    assert token.is_cancelled is True
    assert token.is_paused is False
    assert token.cancel_event.is_set()
    assert token.pause_event.is_set() is False
    with pytest.raises(OperationCancelled) as exc_info:
        token.raise_if_cancelled()
    assert exc_info.value.code == "cancelled"
    assert exc_info.value.exit_code == 130

    token.pause()
    assert token.is_paused is False

    token.reset()
    assert token.is_cancelled is False
    token.checkpoint()
    token.raise_if_cancelled()


def test_cancellation_token_wraps_legacy_events_and_waits():
    cancel = Event()
    pause = Event()
    token = CancellationToken.from_events(
        cancel_event=cancel, pause_event=pause
    )

    assert token.cancel_event is cancel
    assert token.pause_event is pause
    pause.set()
    assert token.is_paused is True
    cancel.set()
    assert token.wait(timeout=0) is True


def test_cancellation_token_async_wait_timeout_cancel_and_resume():
    async def scenario():
        token = CancellationToken()
        assert await token.wait_async(timeout=0.01) is False

        waiter = asyncio.create_task(token.wait_async(timeout=1.0))
        await asyncio.sleep(0.02)
        assert not waiter.done()
        token.cancel()
        assert await asyncio.wait_for(waiter, timeout=0.5) is True
        assert await token.wait_async(timeout=0.1) is True
        with pytest.raises(OperationCancelled):
            await token.wait_until_resumed()

        token.reset()
        token.pause()
        resumed = asyncio.create_task(token.wait_until_resumed())
        await asyncio.sleep(0.02)
        assert not resumed.done()
        token.resume()
        await asyncio.wait_for(resumed, timeout=0.5)

        token.pause()
        cancelling = asyncio.create_task(token.wait_until_resumed())
        await asyncio.sleep(0.02)
        token.cancel()
        with pytest.raises(OperationCancelled):
            await asyncio.wait_for(cancelling, timeout=0.5)

    asyncio.run(scenario())
