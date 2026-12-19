"""sandbox الرياضة: تعبير رمزي بيتنفّذ محليًا بخطوات ونتيجة.

قرار متعمّد (بند ٨): مفيش `subprocess` ومفيش `eval`. بنقرا شجرة AST وبننفّذها
بمفسّر صغير عندنا: أسماء من قايمة SymPy مسموحة، عمليات حسابية، مقارنات، قوائم
وسائط. مفيش `Attribute` ولا `Subscript` ولا `Import` ولا `Lambda` ولا لوب —
يعني مفيش حاجة ممكن تتعلّق، ومفيش وصول لأي شيء بره SymPy.
"""

from __future__ import annotations

import re

import ast

MAX_NODES = 400
MAX_TEXT = 400

SYMBOLS = ("x", "y", "z", "t", "n")

# كل اسم مسموح جوه الـsandbox — مفيش غيرهم.
FUNCS = (
    "solve", "diff", "integrate", "simplify", "expand", "factor", "roots",
    "Eq", "Symbol", "Rational", "Integer", "Float", "sqrt", "sin", "cos",
    "tan", "log", "exp", "Abs", "pi", "E", "oo", "limit", "nsolve", "deg",
)

_BIN_OPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a ** b,
    ast.Mod: lambda a, b: a % b,
}


class SandboxRefused(Exception):
    """تعبير مرفوض — الرسالة للطالب، بلا تفاصيل تقنية."""


def _namespace() -> dict:
    import sympy

    space = {name: getattr(sympy, name) for name in FUNCS}
    for symbol in SYMBOLS:
        space[symbol] = sympy.Symbol(symbol)
    return space


def _count(node: ast.AST) -> int:
    return sum(1 for _ in ast.walk(node))


def _short(value) -> str:
    text = str(value)
    return text if len(text) <= 60 else text[:57] + "…"


def _run(node: ast.AST, space: dict, steps: list):
    if isinstance(node, ast.Expression):
        return _run(node.body, space, steps)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise SandboxRefused("قيمة غير مسموحة في التعبير")
    if isinstance(node, ast.Name):
        if node.id not in space:
            raise SandboxRefused(f"اسم غير مسموح: {node.id}")
        return space[node.id]
    if isinstance(node, ast.UnaryOp):
        value = _run(node.operand, space, steps)
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
        raise SandboxRefused("عملية أحادية غير مسموحة")
    if isinstance(node, ast.BinOp):
        handler = _BIN_OPS.get(type(node.op))
        if handler is None:
            raise SandboxRefused("عملية حسابية غير مسموحة")
        return handler(_run(node.left, space, steps), _run(node.right, space, steps))
    if isinstance(node, (ast.Tuple, ast.List)):
        return [_run(item, space, steps) for item in node.elts]
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCS:
            raise SandboxRefused("دالة غير مسموحة في الـsandbox")
        if node.keywords:
            raise SandboxRefused("وسائط مسمّاة غير مسموحة")
        args = [_run(arg, space, steps) for arg in node.args]
        name = node.func.id
        steps.append(f"{name}({', '.join(_short(a) for a in args)})")
        return space[name](*args)
    raise SandboxRefused("بناء غير مسموح في التعبير")


EQUATION = re.compile(r"[0-9٠-٩سصعxy\s+\-*/^\u00d7\u00f7=().]+=[0-9٠-٩سصعxy\s+\-*/^\u00d7\u00f7().]+")


def extract_equation(question: str) -> str:
    """يطلّع المعادلة من وسط سؤال بالعربي، وإلا بيرجّع النص زي ما هو."""
    body = str(question or "")
    found = EQUATION.search(body)
    return found.group(0).strip() if found else body.strip()


def normalise(expression: str) -> str:
    """«x^2 - 4 = 0» → «solve(Eq(x**2 - 4, 0), x)»؛ و«^» تبقى أس.

    المعادلة بعلامة «=» بتتحل على x تلقائيًا — ده اللي الطالب بيقصده.
    """
    text = str(expression or "").strip().replace("^", "**")
    # ١٦ ديسمبر ٢٠٢٦: «٢س + ٥ = ١٧» كان بيطلع Eq(5, 17) / solve(False, x) /
    # النتيجة: [] — أرقام عربية ومتغير عربي. بنوحّدهم قبل البناء.
    for arabic, latin in zip("٠١٢٣٤٥٦٧٨٩", "0123456789"):
        text = text.replace(arabic, latin)
    for arabic_var, latin_var in (("س", "x"), ("ص", "y"), ("ع", "z")):
        text = text.replace(arabic_var, latin_var)
    text = text.replace("×", "*").replace("÷", "/").replace("−", "-")
    # «2x» معناها 2*x في الرياضة المدرسية، والبايثون مش بيفهمها.
    text = re.sub(r"(\d)\s*([a-zA-Z])", r"\1*\2", text)
    if "=" in text and not text.startswith(("Eq(", "solve(")):
        left, _, right = text.partition("=")
        text = f"solve(Eq({left.strip()}, {right.strip()}), x)"
    return text


def evaluate(expression: str) -> dict:
    """بيرجّع {ok, result, latex, steps} أو {ok:False, error} بلا تفاصيل داخلية."""
    raw = str(expression or "").strip()
    if not raw:
        return {"ok": False, "error": "مفيش مسألة في الطلب"}
    if len(raw) > MAX_TEXT:
        return {"ok": False, "error": "المسألة طويلة أكتر من اللازم"}
    code = normalise(raw)
    try:
        tree = ast.parse(code, mode="eval")
    except SyntaxError:
        return {"ok": False, "error": "مش قادر أقرا المسألة — اكتبها بصيغة أوضح"}
    if _count(tree) > MAX_NODES:
        return {"ok": False, "error": "المسألة فيها تفاصيل أكتر من المسموح"}
    steps: list = []
    try:
        value = _run(tree, _namespace(), steps)
    except SandboxRefused as refusal:
        return {"ok": False, "error": str(refusal)}
    except ZeroDivisionError:
        return {"ok": False, "error": "القسمة على صفر"}
    except Exception:  # noqa: BLE001 — أي فشل من SymPy = رسالة عامة
        return {"ok": False, "error": "مش قادر أحل المسألة دي"}
    try:
        import sympy

        text = sympy.sstr(value)
        latex = sympy.latex(value)
    except Exception:  # noqa: BLE001
        text, latex = str(value), ""
    return {"ok": True, "result": text, "latex": latex,
            "steps": steps[-4:], "input": code}
