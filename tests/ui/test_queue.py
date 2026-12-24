from openaudio.core.models import TrackMetadata
from openaudio.ui.tui.queue import PlaybackQueue, QueueEntry


def _entries(*titles: str) -> list[QueueEntry]:
    return [
        QueueEntry(track=TrackMetadata(title=title, artists=["Artist"]))
        for title in titles
    ]


def test_queue_steps_through_entries_with_repeat_modes():
    queue = PlaybackQueue()
    queue.set_entries(
        _entries("One", "Two", "Three"), start_index=1, source_label="Test"
    )

    assert queue.current.track.title == "Two"
    assert queue.next_index() == 2
    assert queue.previous_index() == 0

    queue.index = 2
    assert queue.next_index() is None
    assert queue.next_index(auto=True) is None

    queue.repeat = "all"
    assert queue.next_index(auto=True) == 0
    queue.index = 0
    assert queue.previous_index() == 2

    queue.repeat = "one"
    assert queue.next_index(auto=True) == 0
    assert queue.next_index(auto=False) == 1


def test_queue_shuffle_keeps_current_track_first_and_cycles_repeat():
    queue = PlaybackQueue()
    queue.set_entries(_entries("One", "Two", "Three"), start_index=0)
    queue._random.seed(7)

    assert queue.toggle_shuffle() is True
    assert queue._order[0] == 0
    assert sorted(queue._order) == [0, 1, 2]

    appended_start = len(queue.entries)
    queue.append(_entries("Four"))
    assert sorted(queue._order) == [0, 1, 2, 3]
    assert queue._order[-1] == appended_start

    assert queue.cycle_repeat() == "all"
    assert queue.cycle_repeat() == "one"
    assert queue.cycle_repeat() == "off"
    assert queue.toggle_shuffle() is False
    assert queue._order == [0, 1, 2, 3]


def test_queue_removal_adjusts_current_index_and_order():
    queue = PlaybackQueue()
    queue.set_entries(_entries("One", "Two", "Three"), start_index=1)
    queue.toggle_shuffle()
    queue._order = [0, 1, 2]
    queue.index = 1

    removed = queue.remove(0)

    assert removed.track.title == "One"
    assert queue.index == 0
    assert queue.current.track.title == "Two"
    assert [entry.track.title for entry in queue.entries] == ["Two", "Three"]
    assert queue._order == [0, 1]

    queue.remove(0)
    assert queue.current.track.title == "Three"
    queue.remove(0)
    assert queue.current is None
    assert queue.index == -1
    assert queue.remove(3) is None


def test_queue_clear_and_empty_behaviour():
    queue = PlaybackQueue()
    queue.set_entries(_entries())
    queue.toggle_shuffle()

    assert queue.current is None
    assert queue.next_index() is None
    assert queue.previous_index() is None
    assert queue.remove(0) is None

    queue.set_entries(_entries("One", "Two"))
    queue.clear()
    assert len(queue) == 0
    assert queue.source_label == ""
    assert queue.next_index() is None
