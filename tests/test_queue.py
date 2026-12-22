from anony.helpers._queue import Queue


class Item:
    def __init__(self, item_id):
        self.id = item_id


def test_remove_upcoming_preserves_current_track():
    queue = Queue()
    queue.add(1, Item("current"))
    queue.add(1, Item("one"))
    queue.add(1, Item("two"))

    removed = queue.remove_upcoming(1, 1)

    assert removed.id == "one"
    assert [item.id for item in queue.get_queue(1)] == ["current", "two"]


def test_move_to_front_preserves_other_order():
    queue = Queue()
    for item_id in ("current", "one", "two", "three"):
        queue.add(1, Item(item_id))

    moved = queue.move_to_front(1, 3)

    assert moved.id == "three"
    assert [item.id for item in queue.get_queue(1)] == [
        "current", "three", "one", "two"
    ]


def test_queue_position_validation():
    queue = Queue()
    queue.add(1, Item("current"))

    assert queue.remove_upcoming(1, 1) is None
    assert queue.move_to_front(1, 1) is None
