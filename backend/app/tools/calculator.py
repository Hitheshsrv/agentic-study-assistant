"""
A safe arithmetic evaluator.

We deliberately do NOT use Python's built-in eval()/exec() — that would let
the LLM (or a prompt-injected user) execute arbitrary Python, including
imports, file access, etc. Instead we parse the expression into an AST and
walk it ourselves, only permitting a whitelist of numeric operations and
functions. Anything outside that whitelist raises an error instead of
running.
"""

import ast
import math
import operator
from typing import Any, Dict

# Whitelisted binary/unary operators mapped to their implementations.
_ALLOWED_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_ALLOWED_UNARYOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

# Whitelisted functions the expression is allowed to call.
_ALLOWED_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
}


class UnsafeExpressionError(Exception):
    """Raised when the expression contains a disallowed construct."""


def _eval_node(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise UnsafeExpressionError(f"Non-numeric constant: {node.value!r}")

    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _ALLOWED_BINOPS:
            raise UnsafeExpressionError(f"Operator not allowed: {op_type.__name__}")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        return _ALLOWED_BINOPS[op_type](left, right)

    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _ALLOWED_UNARYOPS:
            raise UnsafeExpressionError(f"Unary operator not allowed: {op_type.__name__}")
        return _ALLOWED_UNARYOPS[op_type](_eval_node(node.operand))

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
            raise UnsafeExpressionError("Function call not allowed")
        args = [_eval_node(arg) for arg in node.args]
        return _ALLOWED_FUNCS[node.func.id](*args)

    if isinstance(node, ast.List):
        return [_eval_node(elt) for elt in node.elts]

    if isinstance(node, ast.Tuple):
        return tuple(_eval_node(elt) for elt in node.elts)

    raise UnsafeExpressionError(f"Unsupported syntax: {type(node).__name__}")


def run_calculator(expression: str) -> Dict[str, Any]:
    """
    Safely evaluate an arithmetic expression string.

    Returns:
        {"result": <number>} on success, or
        {"error": "<message>"} on failure — never raises, because tool
        functions should hand structured errors back to the LLM rather
        than crashing the request.
    """
    try:
        parsed = ast.parse(expression, mode="eval")
        result = _eval_node(parsed)
        return {"result": result}
    except ZeroDivisionError:
        return {"error": "Division by zero."}
    except UnsafeExpressionError as e:
        return {"error": f"Expression rejected: {e}"}
    except (SyntaxError, TypeError, ValueError) as e:
        return {"error": f"Could not evaluate expression: {e}"}
