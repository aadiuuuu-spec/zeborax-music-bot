import importlib.util
import tempfile
import time
import unittest
from pathlib import Path


_HELPER = Path(__file__).resolve().parents[1] / "anony" / "helpers" / "_download.py"
_SPEC = importlib.util.spec_from_file_location("download_helpers", _HELPER)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
cleanup_download_cache = _MODULE.cleanup_download_cache
download_rejection = _MODULE.download_rejection
safe_file_extension = _MODULE.safe_file_extension
valid_video_id = _MODULE.valid_video_id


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

    def test_video_id_validation(self):
        self.assertTrue(valid_video_id("dQw4w9WgXcQ"))
        self.assertFalse(valid_video_id("../secrets"))
        self.assertFalse(valid_video_id(""))

    def test_cache_cleanup_removes_stale_and_partial_but_keeps_recent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stale = root / "old.webm"
            partial = root / "new.mp4.part"
            recent = root / "fresh.webm"
            for item in (stale, partial, recent):
                item.write_bytes(b"x")
            old = time.time() - 10 * 86400
            import os
            os.utime(stale, (old, old))
            self.assertEqual(cleanup_download_cache(tmp, max_age_days=7), 2)
            self.assertFalse(stale.exists())
            self.assertFalse(partial.exists())
            self.assertTrue(recent.exists())


if __name__ == "__main__":
    unittest.main()
