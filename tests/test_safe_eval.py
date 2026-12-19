import importlib.util
import unittest
from pathlib import Path

_HELPER = Path(__file__).resolve().parents[1] / "anony" / "helpers" / "_exec.py"
_SPEC = importlib.util.spec_from_file_location("safe_eval_helper", _HELPER)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)
safe_eval_expression = _MODULE.safe_eval_expression


class SafeEvalTests(unittest.TestCase):
    def test_basic_arithmetic(self):
        self.assertEqual(safe_eval_expression("(12 + 8) * 3"), 60)
        self.assertEqual(safe_eval_expression("2 ** 8"), 256)
        self.assertEqual(safe_eval_expression("-7 // 2"), -4)

    def test_rejects_names_calls_and_attributes(self):
        for expression in ("__import__('os')", "open('x')", "().__class__", "x + 1"):
            with self.subTest(expression=expression):
                with self.assertRaises(ValueError):
                    safe_eval_expression(expression)

    def test_rejects_statements_and_containers(self):
        for expression in ("x = 1", "[1, 2]", "{'a': 1}", "lambda: 1"):
            with self.subTest(expression=expression):
                with self.assertRaises((SyntaxError, ValueError)):
                    safe_eval_expression(expression)

    def test_bounds_expression_and_power(self):
        with self.assertRaises(ValueError):
            safe_eval_expression(("1+" * 150) + "1")
        with self.assertRaises(ValueError):
            safe_eval_expression("2 ** 101")

    def test_zero_division(self):
        with self.assertRaises(ZeroDivisionError):
            safe_eval_expression("5 / 0")


if __name__ == "__main__":
    unittest.main()
