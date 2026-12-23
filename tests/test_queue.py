import importlib.util
import sys
import types
import unittest
from pathlib import Path


_ROOT = Path(__file__).resolve().parents[1]
_HELPERS_DIR = _ROOT / "anony" / "helpers"

# Load the two pure queue modules without importing the full Telegram bot package.
_anony = sys.modules.setdefault("anony", types.ModuleType("anony"))
_anony.__path__ = [str(_ROOT / "anony")]
_helpers = sys.modules.setdefault("anony.helpers", types.ModuleType("anony.helpers"))
_helpers.__path__ = [str(_HELPERS_DIR)]

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_load("anony.helpers._dataclass", _HELPERS_DIR / "_dataclass.py")
_QUEUE_MODULE = _load("anony.helpers._queue", _HELPERS_DIR / "_queue.py")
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
