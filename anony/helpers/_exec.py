# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic

import ast
import math
import operator


_MAX_SOURCE_LENGTH = 256
_MAX_NODES = 64
_MAX_INT_BITS = 4096
_MAX_ABS_FLOAT = 1e100
_MAX_POWER = 100

_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _check_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Only real numbers are supported.")
    if isinstance(value, int):
        if value.bit_length() > _MAX_INT_BITS:
            raise ValueError("Integer result is too large.")
    elif not math.isfinite(value) or abs(value) > _MAX_ABS_FLOAT:
        raise ValueError("Number is outside the supported range.")
    return value


def _evaluate(node):
    if isinstance(node, ast.Constant):
        return _check_number(node.value)

    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        return _check_number(_UNARY_OPERATORS[type(node.op)](_evaluate(node.operand)))

    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _evaluate(node.left)
        right = _evaluate(node.right)
        if isinstance(node.op, ast.Pow):
            if abs(right) > _MAX_POWER:
                raise ValueError("Exponent is too large.")
            if abs(left) > 1_000_000 and right > 1:
                raise ValueError("Power result is too large.")
        return _check_number(_BINARY_OPERATORS[type(node.op)](left, right))

    raise ValueError("Only basic arithmetic is allowed; names, calls and Python statements are blocked.")


def safe_eval_expression(expression):
    """Evaluate a small arithmetic expression without eval(), exec(), or builtins."""
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Enter an arithmetic expression.")
    if len(expression) > _MAX_SOURCE_LENGTH:
        raise ValueError("Expression is too long.")

    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > _MAX_NODES:
        raise ValueError("Expression is too complex.")
    return _evaluate(tree.body)


def format_exception(exc, tb=None):
    """Retained compatibility formatter; no dynamic code execution is provided."""
    import os
    import traceback

    if tb is None:
        tb = traceback.extract_tb(exc.__traceback__)
    cwd = os.getcwd()
    for frame in tb:
        if cwd in frame.filename:
            frame.filename = os.path.relpath(frame.filename)
    return (
        "Traceback (most recent call last):\n"
        f"{''.join(traceback.format_list(tb))}"
        f"{type(exc).__name__}{': ' + str(exc) if str(exc) else ''}"
    )
