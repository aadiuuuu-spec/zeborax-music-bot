import importlib.util
import unittest
from pathlib import Path


_HELPER = Path(__file__).resolve().parents[1] / "anony" / "helpers" / "_download.py"
_SPEC = importlib.util.spec_from_file_location("download_helpers", _HELPER)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
download_rejection = _MODULE.download_rejection
safe_file_extension = _MODULE.safe_file_extension


class DownloadHelperTests(unittest.TestCase):
    def test_extension_is_path_safe(self):
        self.assertEqual(safe_file_extension("../../evil.mp3", "audio/mpeg"), "mp3")
        self.assertEqual(safe_file_extension("track", "audio/mpeg"), "mp3")
        self.assertEqual(safe_file_extension("bad/name.!!!", None), "bin")

    def test_download_limits(self):
        self.assertIsNone(download_rejection(120, 1024, 300, 2048))
        self.assertEqual(download_rejection(301, 1, 300, 2048), "duration")
        self.assertEqual(download_rejection(1, 2049, 300, 2048), "size")

    def test_duration_limit_has_priority(self):
        self.assertEqual(download_rejection(301, 2049, 300, 2048), "duration")


if __name__ == "__main__":
    unittest.main()
