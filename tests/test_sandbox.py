import importlib.util
import os
import unittest
from pathlib import Path
from unittest.mock import patch

_HELPER = Path(__file__).resolve().parents[1] / "anony" / "helpers" / "sandbox.py"
_SPEC = importlib.util.spec_from_file_location("sandbox_helper", _HELPER)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)


class SandboxValidationTests(unittest.TestCase):
    def test_accepts_bounded_python_source(self):
        self.assertEqual(_MODULE.validate_source("print(1 + 1)"), "print(1 + 1)")

    def test_rejects_empty_and_oversized_source(self):
        with self.assertRaises(ValueError):
            _MODULE.validate_source("  ")
        with self.assertRaises(ValueError):
            _MODULE.validate_source("x" * (_MODULE.MAX_SOURCE_LENGTH + 1))

    def test_requires_private_or_https_sandbox_url(self):
        with patch.dict(os.environ, {"EXEC_SANDBOX_URL": "http://example.com"}):
            with self.assertRaises(_MODULE.SandboxError):
                _MODULE.get_sandbox_url()
        with patch.dict(os.environ, {"EXEC_SANDBOX_URL": "http://exec-sandbox.railway.internal:2000"}):
            self.assertEqual(
                _MODULE.get_sandbox_url(),
                "http://exec-sandbox.railway.internal:2000/api/v2",
            )
        with patch.dict(os.environ, {"EXEC_SANDBOX_URL": "https://sandbox.example/api/v2"}):
            self.assertEqual(
                _MODULE.get_sandbox_url(),
                "https://sandbox.example/api/v2",
            )


if __name__ == "__main__":
    unittest.main()
