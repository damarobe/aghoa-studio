"""Safe evaluation of a user formula such as  sum(x**2 - 10*cos(2*pi*x) + 10)."""
import ast

import numpy as np

_FUN = {"sin": np.sin, "cos": np.cos, "tan": np.tan, "exp": np.exp, "log": np.log, "sqrt": np.sqrt, "abs": np.abs,
        "tanh": np.tanh, "floor": np.floor, "arctan": np.arctan, "sign": np.sign,
        "sum": lambda v: np.sum(v, -1), "prod": lambda v: np.prod(v, -1), "mean": lambda v: np.mean(v, -1),
        "max": lambda v: np.max(v, -1), "min": lambda v: np.min(v, -1)}
_CONST = {"pi": np.pi, "e": np.e}
_BIN = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide, ast.Pow: np.power,
        ast.Mod: np.mod}


class FormulaError(ValueError):
    pass


def _index(node, d):
    def num(n, default):
        if n is None:
            return default
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and isinstance(n.operand, ast.Constant):
            n = ast.Constant(-n.operand.value)
        if isinstance(n, ast.Constant) and type(n.value) is int:
            return n.value
        raise FormulaError("An index must be a whole number, as in x[0] or x[1:].")
    if isinstance(node, ast.Slice):
        return slice(num(node.lower, None), num(node.upper, None), num(node.step, None))
    k = num(node, 0)
    if not -d <= k < d:
        raise FormulaError(f"x[{k}] does not exist for d = {d}.")
    return k


def _ev(n, env, d):
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return float(n.value)
    if isinstance(n, ast.Name):
        if n.id in env:
            return env[n.id]
        raise FormulaError(f"Unknown name '{n.id}'. Use x, d, i, pi, e and the listed functions.")
    if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
        return _BIN[type(n.op)](_ev(n.left, env, d), _ev(n.right, env, d))
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        v = _ev(n.operand, env, d)
        return -v if isinstance(n.op, ast.USub) else v
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUN and len(n.args) == 1 \
            and not n.keywords:
        return _FUN[n.func.id](_ev(n.args[0], env, d))
    if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id in ("x", "i"):
        return env[n.value.id][..., _index(n.slice, d)]
    raise FormulaError("This formula uses something that is not supported here.")


def compile_formula(text, d):
    if len(text) > 600:
        raise FormulaError("The formula is longer than 600 characters.")
    try:
        tree = ast.parse(text.strip(), mode="eval").body
    except SyntaxError as err:
        raise FormulaError("The formula could not be read. Check brackets and operators.") from err

    def f(X):
        X = np.atleast_2d(X)
        env = {"x": X, "d": float(d), "i": np.arange(1.0, d + 1), **_CONST}
        with np.errstate(all="ignore"):
            v = np.asarray(_ev(tree, env, d), float)
        if v.ndim == 0:
            return np.full(len(X), float(v))
        if v.shape != (len(X),):
            raise FormulaError("The formula returns one value per coordinate. Wrap it in sum( ... ).")
        return v

    f(np.zeros((3, d)) + 0.5)
    return f
