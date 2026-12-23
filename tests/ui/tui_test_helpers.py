import asyncio


async def _wait_for(pilot, predicate, *, timeout=5.0, interval=0.01):
    """Wait for a UI condition instead of sleeping for a fixed duration."""
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate():
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("Timed out waiting for UI condition")
        await pilot.pause(interval)


async def _wait_for_worker(pilot, worker, *, timeout=5.0):
    """Wait for a Textual worker to finish and flush its UI updates."""
    await asyncio.wait_for(worker.wait(), timeout=timeout)
    await pilot.pause()


async def _click(pilot, target, **kwargs):
    """Click a widget once it is laid out, unobscured, and ready for input."""
    widget = (
        pilot.app.screen.query_one(target) if isinstance(target, str) else target
    )

    def clickable():
        if (
            widget.has_class("-active")
            or widget.has_class("hidden")
            or not widget.display
            or not widget.is_on_screen
        ):
            return False
        region = widget.region
        if region.width <= 0 or region.height <= 0:
            return False
        offset_x, offset_y = kwargs.get("offset", (0, 0))
        x = region.x + offset_x
        y = region.y + offset_y
        if x < 0 or y < 0 or x >= pilot.app.size.width or y >= pilot.app.size.height:
            return False
        try:
            hit, _ = pilot.app.get_widget_at(x, y)
        except Exception:
            return False
        return hit is widget

    await _wait_for(pilot, clickable)
    assert await pilot.click(widget, **kwargs)
    await pilot.pause()


class _FakeQueueSession:
    vlc = type(
        "FakeQueueVLC",
        (),
        {
            "State": type(
                "State",
                (),
                {
                    "Playing": object(),
                    "Ended": object(),
                    "Error": object(),
                    "Paused": object(),
                },
            )
        },
    )

    def __init__(self):
        self.state = self.vlc.State.Playing
        self.current_time_ms = 0
        self.duration_ms = 100_000
        self.closed = False

    def pause(self):
        self.state = self.vlc.State.Paused

    def resume(self):
        self.state = self.vlc.State.Playing

    def close(self):
        self.closed = True
