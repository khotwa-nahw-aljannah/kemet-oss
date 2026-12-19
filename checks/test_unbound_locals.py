"""قراءة اسم قبل إسناده في نفس الدالة = UnboundLocalError في وقت التشغيل.

١٧ ديسمبر ٢٠٢٦: سطر واحد بيقرا `model_text` فوق المولّد اللي بيسنده تحت،
فكل طلب شات رجع ٢٠٠ فاضي من bf21b58 لـ 6130991. التستات كلها كانت خضرا
لأنها بتنده الدوال، مش المدخل الحقيقي.
"""
import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent / "app"


def _functions(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def _read_before_write(fn):
    """أسماء بتتقري قبل أول إسناد ليها جوه الدالة، وهي مسندة فيها."""
    stores, loads = {}, []
    args = {a.arg for a in list(fn.args.args) + list(fn.args.kwonlyargs)}
    if fn.args.vararg:
        args.add(fn.args.vararg.arg)
    if fn.args.kwarg:
        args.add(fn.args.kwarg.arg)
    for node in ast.walk(fn):
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Store):
                stores.setdefault(node.id, node.lineno)
            else:
                loads.append((node.id, node.lineno))
    # أسماء داخل دوال متداخلة مالهاش علاقة بمحيط الدالة الأم
    # أهداف for والمولّدات بتتقرا جوه نفس السطر اللي بتتعرّف فيه.
    loop_targets = set()
    for node in ast.walk(fn):
        if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            for sub in ast.walk(node.target):
                if isinstance(sub, ast.Name):
                    loop_targets.add(sub.id)
    nested = set()
    for inner in _functions(fn):
        if inner is not fn:
            for node in ast.walk(inner):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    nested.add(node.id)
    bad = []
    for name, line in loads:
        first = stores.get(name)
        if first is None or name in args or name in nested or name in loop_targets:
            continue
        if line < first:
            bad.append((name, line, first))
    return bad


def test_the_chat_generator_does_not_read_a_name_before_assigning_it():
    """الفحص العام بيطلّع حالات آمنة (إسناد في فرع وقراءة في فرع تاني)،
    فالتست بيقفل الحالة اللي وقعت فعلًا: اسم بيتقرا فوق المولّد وبيتسند جوّه."""
    path = ROOT / "api.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    offenders = []
    for fn in _functions(tree):
        if fn.name != "chunks":
            continue
        for name, line, first in _read_before_write(fn):
            if name in ("model_text", "_question_text", "_topic_hold"):
                offenders.append(f"{path.name}:{line} يقرا {name} قبل إسناده (سطر {first})")
    assert not offenders, "\n".join(offenders)
