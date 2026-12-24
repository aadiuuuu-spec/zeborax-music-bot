import importlib.util
import unittest
from pathlib import Path


_HELPER = Path(__file__).resolve().parents[1] / "anony" / "helpers" / "_nightmode.py"
_SPEC = importlib.util.spec_from_file_location("nightmode_helpers", _HELPER)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
permissions_to_restore = _MODULE.permissions_to_restore


class NightModePermissionTests(unittest.TestCase):
    def test_restores_only_the_permission_night_mode_changed(self):
        original = {
            "can_send_messages": True,
            "can_send_photos": True,
            "can_invite_users": False,
        }
        current = {
            "can_send_messages": False,
            "can_send_photos": False,
            "can_invite_users": True,
        }
        self.assertEqual(
            permissions_to_restore(original, current),
            {"can_send_messages": True},
        )

    def test_does_not_overwrite_admin_change_to_locked_permission(self):
        self.assertEqual(
            permissions_to_restore(
                {"can_send_messages": True},
                {"can_send_messages": True},
            ),
            {},
        )

    def test_handles_missing_snapshot(self):
        self.assertEqual(permissions_to_restore({}, {"can_send_messages": False}), {})


if __name__ == "__main__":
    unittest.main()
