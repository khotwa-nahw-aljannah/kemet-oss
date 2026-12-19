"""حاسبة بخطوات: الحل مش رقم بس، وإحنا مش بننفّذ أي كود من المستخدم.

التقييم بيتم على شجرة تعبير مسموحة (أرقام وعمليات)، فأي محاولة استدعاء دالة
أو اسم متغير بتترفض. والخطوات بتتكتب بالعامية المصرية من الشجرة نفسها.
"""
from __future__ import annotations

import ast
import math

OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd)
FUNCS = {"sqrt": math.sqrt, "abs": abs, "round": round}

# حدود صريحة: رسالة واحدة مش هتوقف البوت ولا تستهلك ذاكرة السيرفر.
MAX_CHARS = 200
MAX_NODES = 200
MAX_DEPTH = 40
MAX_EXPONENT = 1000
MAX_DIGITS = 3000


class MathError(ValueError):
    """تعبير مش مسموح أو مش مفهوم."""


def _guard(work):
    """أي حساب بيتم جوّه هنا: أي فشل بيتحوّل لـMathError، مش استثناء خام."""
    try:
        return work()
    except MathError:
        raise
    except (ArithmeticError, ValueError, RecursionError, MemoryError) as exc:
        raise MathError(f"التعبير مش قابل للحساب ({type(exc).__name__})") from exc


def _check(node: ast.AST, depth: int = 0, counter: list | None = None) -> None:
    counter = counter if counter is not None else [0]
    counter[0] += 1
    if counter[0] > MAX_NODES:
        raise MathError("التعبير طويل أوي")
    if depth > MAX_DEPTH:
        raise MathError("التعبير متداخل أوي")
    if isinstance(node, ast.Expression):
        _check(node.body, depth + 1, counter)
    elif isinstance(node, ast.BinOp):
        if not isinstance(node.op, OPS):
            raise MathError(f"عملية مش مسموحة: {type(node.op).__name__}")
        _check(node.left, depth + 1, counter)
        _check(node.right, depth + 1, counter)
    elif isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, OPS):
            raise MathError("عملية أحادية مش مسموحة")
        _check(node.operand, depth + 1, counter)
    elif isinstance(node, ast.Constant):
        if not isinstance(node.value, (int, float)):
            raise MathError("مسموح أرقام بس")
    elif isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCS:
            raise MathError(f"دالة مش مسموحة: {getattr(node.func, 'id', '?')}")
        for arg in node.args:
            _check(arg, depth + 1, counter)
    else:
        raise MathError(f"جزء مش مسموح: {type(node).__name__}")


DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def parse(expression: str) -> ast.Expression:
    if len(expression or "") > MAX_CHARS:
        raise MathError("التعبير طويل أوي")
    prepared = (expression or "").translate(DIGITS)
    prepared = prepared.replace("×", "*").replace("÷", "/").replace("^", "**")
    try:
        tree = ast.parse(prepared, mode="eval")
    except SyntaxError as exc:
        raise MathError("التعبير مش مكتوب صح") from exc
    _check(tree)
    return tree


def evaluate(expression: str) -> float:
    tree = parse(expression)
    return _guard(lambda: _eval(tree.body))


def _eval(node: ast.AST):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp):
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise MathError("القسمة على صفر مش معرّفة")
            return left / right
        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_EXPONENT:
                raise MathError(f"الأس كبير أوي (أقصى {MAX_EXPONENT})")
            if isinstance(left, int) and isinstance(right, int) and right > 0 and left:
                digits = right * math.log10(abs(left))
                if digits > MAX_DIGITS:
                    raise MathError("الناتج كبير أوي")
            return left ** right
        if right == 0:
            raise MathError("باقي القسمة على صفر مش معرّف")
        return left % right
    if isinstance(node, ast.UnaryOp):
        value = _eval(node.operand)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.Call):
        return FUNCS[node.func.id](*[_eval(arg) for arg in node.args])
    raise MathError("جزء مش مفهوم")


def steps(expression: str) -> list[str]:
    """خطوات مفهومة: كل عملية لوحدها وبالنتيجة."""
    return _guard(lambda: _steps(expression))


def _steps(expression: str) -> list[str]:
    tree = parse(expression)
    out: list[str] = []

    def walk(node: ast.AST, depth: int = 1) -> float:
        if isinstance(node, ast.BinOp):
            left = walk(node.left, depth + 1)
            right = walk(node.right, depth + 1)
            symbol = {ast.Add: "+", ast.Sub: "-", ast.Mult: "×",
                      ast.Div: "÷", ast.Pow: "^", ast.Mod: "%"}[type(node.op)]
            value = _eval(node)
            out.append(f"{depth}. احسب {_fmt(left)} {symbol} {_fmt(right)} = {_fmt(value)}")
            return value
        if isinstance(node, ast.UnaryOp):
            value = _eval(node)
            out.append(f"{depth}. غيّر الإشارة ← {_fmt(value)}")
            return value
        if isinstance(node, ast.Call):
            value = _eval(node)
            out.append(f"{depth}. {node.func.id} ← {_fmt(value)}")
            return value
        return _eval(node)

    total = walk(tree.body)
    out.append(f"الناتج النهائي: {_fmt(total)}")
    return out


def _fmt(value) -> str:
    if isinstance(value, int) and value.bit_length() > MAX_DIGITS * 3.33:
        raise MathError("الناتج كبير أوي إنه يتكتب")
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.6g}"
    return str(value)


def solve(expression: str) -> dict:
    def work():
        value = evaluate(expression)
        return {"value": value, "display": _fmt(value), "steps": steps(expression)}

    return _guard(work)
