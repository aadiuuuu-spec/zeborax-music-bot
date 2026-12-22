import importlib.util
import unittest
from pathlib import Path


_QUEUE_FILE = Path(__file__).resolve().parents[1] / "anony" / "helpers" / "_queue.py"
_SPEC = importlib.util.spec_from_file_location("queue_helpers", _QUEUE_FILE)
_QUEUE_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_QUEUE_MODULE)
Queue = _QUEUE_MODULE.Queue


class Item:
    def __init__(self, item_id):
        self.id = item_id


class QueueHelpersTests(unittest.TestCase):
    def test_remove_upcoming_preserves_current_track(self):
        queue = Queue()
        queue.add(1, Item("current"))
        queue.add(1, Item("one"))
        queue.add(1, Item("two"))

        removed = queue.remove_upcoming(1, 1)

        self.assertEqual(removed.id, "one")
        self.assertEqual(
            [item.id for item in queue.get_queue(1)],
            ["current", "two"],
        )

    def test_move_to_front_preserves_other_order(self):
        queue = Queue()
        for item_id in ("current", "one", "two", "three"):
            queue.add(1, Item(item_id))

        moved = queue.move_to_front(1, 3)

        self.assertEqual(moved.id, "three")
        self.assertEqual(
            [item.id for item in queue.get_queue(1)],
            ["current", "three", "one", "two"],
        )

    def test_queue_position_validation(self):
        queue = Queue()
        queue.add(1, Item("current"))

        self.assertIsNone(queue.remove_upcoming(1, 1))
        self.assertIsNone(queue.move_to_front(1, 1))


if __name__ == "__main__":
    unittest.main()
