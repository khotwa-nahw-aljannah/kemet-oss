"""مولّدات الأسئلة وبوابة اعتمادها: من جدول المصدر، من شروط القاعدة، من المثال المحلول،
مشتتات من أخطاء موثقة، حالات تطبيق مقيدة، الشاهد والقاعدة، أرقام بديلة، الرسم البياني،
الشرط المضاد، بوابة الاعتماد، سجل الإثبات، إعادة الإنتاج، ومقاومة اختراع الإجابة.

بنود دفعة ٩ (high): ١١٨١–١٢٠٠.
"""
from __future__ import annotations

from kemet_ext.question_lifecycle import source_digest

INSUFFICIENT = "المصدر غير كافٍ"


def _insufficient(reason: str) -> dict:
    return {"ok": False, "insufficient": True, "state": INSUFFICIENT, "verdict": reason}


# ------------------------------------------------------------- ١١٨١ جدول المصدر

def from_source_table(table: dict) -> dict:
    """الجدول لـJSON بالعناوين والصفوف والوحدات، ومسودات أسئلة محسوبة من البيانات (البند ١١٨١)."""
    columns = list(table.get("columns") or [])
    rows = list(table.get("rows") or [])
    if not columns or not rows:
        return _insufficient("الجدول من غير عناوين أو صفوف")
    if any(len(r) != len(columns) for r in rows):
        return {"ok": False, "verdict": "صفوف بعدد أعمدة مختلف"}
    payload = {"columns": columns, "units": list(table.get("units") or []), "rows": rows}
    numeric = columns.index(table["numeric_column"]) if table.get("numeric_column") in columns else None
    drafts = []
    if numeric is not None:
        first = rows[0][numeric]
        drafts.append({"kind": "استخراج قيمة", "stem": f"ما قيمة {columns[numeric]} في أول صف؟",
                       "answer": first})
        if len(rows) >= 2:
            try:
                diff = float(rows[1][numeric]) - float(rows[0][numeric])
                drafts.append({"kind": "مقارنة صفين",
                               "stem": f"ما الفرق في {columns[numeric]} بين الصف الأول والثاني؟",
                               "answer": diff})
            except (TypeError, ValueError):
                return {"ok": False, "verdict": "العمود الرقمي فيه قيمة مش رقم"}
    if not drafts:
        return _insufficient("مفيش عمود رقمي يسمح بتوليد سؤال محسوب")
    return {"ok": True, "data": payload, "drafts": drafts,
            "verdict": f"{len(drafts)} مسودة من {len(rows)} صف"}


# ------------------------------------------------------------- ١١٨٣ شروط القاعدة

def from_rule_conditions(rule: dict) -> dict:
    """شروط القاعدة كعناصر مستقلة بمواضعها، وسؤال الشرط الناقص (البند ١١٨٣)."""
    conditions = list(rule.get("conditions") or [])
    if len(conditions) < 2:
        return _insufficient("القاعدة أقل من شرطين — مفيش سؤال شرط ناقص")
    bad = [c for c in conditions if not str(c.get("source_position") or "").strip()]
    if bad:
        return {"ok": False, "bad": len(bad), "verdict": "شرط من غير موضع مصدري"}
    missing = conditions[0]
    options = [c.get("text", "") for c in conditions]
    return {"ok": True, "conditions": len(conditions),
            "stem": "أي الشروط ناقص في الحالة المعروضة؟",
            "answer": missing.get("text", ""), "options": options,
            "verdict": f"سؤال الشرط الناقص من {len(conditions)} شروط بمواضعها"}


# ------------------------------------------------------------- ١١٨٤ المثال المحلول

def from_solved_example(example: dict) -> dict:
    """المعطيات والخطوات والنتيجة، وأسئلة منفصلة: القانون، تفسير خطوة، التحقق (البند ١١٨٤)."""
    givens = list(example.get("givens") or [])
    steps = list(example.get("steps") or [])
    result = example.get("result")
    if not givens or not steps or result in (None, ""):
        return _insufficient("المثال ناقص: معطيات/خطوات/نتيجة")
    if not str(example.get("law") or "").strip():
        return _insufficient("المثال من غير قانون محدد")
    drafts = [
        {"kind": "اختيار القانون", "stem": "أي قانون يُستخدم في الحل؟", "answer": example["law"]},
        {"kind": "تفسير خطوة", "stem": f"لماذا ننتقل من {steps[0]} إلى {steps[-1]}؟",
         "answer": example.get("step_reason", "")},
        {"kind": "التحقق من النتيجة", "stem": "هل النتيجة متسقة مع المعطيات؟", "answer": result},
    ]
    if not drafts[1]["answer"]:
        return _insufficient("مفيش تفسير مسجل لخطوة الحل")
    return {"ok": True, "drafts": drafts,
            "verdict": f"{len(drafts)} سؤال من مثال محلول ({len(givens)} معطى)"}


# ------------------------------------------------------------- ١١٨٥ المشتتات

def distractors_from_errors(errors, key: str) -> dict:
    """مشتتات من أخطاء موثقة بسبب لكل مشتت، وممنوع مشتت صحيح (البند ١١٨٥)."""
    rows = list(errors or [])
    if len(rows) < 2:
        return _insufficient("أخطاء موثقة أقل من اتنين — مفيش مشتتات كفاية")
    unbound = [e for e in rows if not str(e.get("cause") or "").strip()]
    if unbound:
        return {"ok": False, "unbound": len(unbound),
                "verdict": "مشتت من غير سبب خطأ موثق"}
    duplicates = [e for e in rows if str(e.get("text")) == str(key)]
    if duplicates:
        return {"ok": False, "verdict": "فيه مشتت مطابق للإجابة الصحيحة — مرفوض"}
    options = [key] + [e.get("text", "") for e in rows]
    if len(set(options)) != len(options):
        return {"ok": False, "verdict": "مشتتات مكررة"}
    return {"ok": True, "options": options, "causes": [e["cause"] for e in rows],
            "verdict": f"{len(rows)} مشتت كل واحد مرتبط بسبب خطأ"}


# ------------------------------------------------------------- ١١٩٠ حالة مقيدة

def constrained_case(rule: dict, case: dict, verified_by: str = "") -> dict:
    """حالة لا تتجاوز شروط القاعدة، وتتحقق بمحرك قواعد أو مراجع بشري (البند ١١٩٠)."""
    conditions = list(rule.get("conditions") or [])
    if not conditions:
        return _insufficient("القاعدة من غير شروط موثقة")
    missing = [c.get("text") for c in conditions if c.get("text") not in (case.get("stated") or [])]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "الحالة بتتجاوز شروط القاعدة: " + "، ".join(str(m) for m in missing)}
    if verified_by not in ("محرك قواعد", "مراجع بشري"):
        return {"ok": False, "blocked": True,
                "verdict": "الحل مش متحقق بمحرك قواعد ولا بمراجع بشري"}
    return {"ok": True, "verified_by": verified_by,
            "verdict": f"حالة مقيدة ب{len(conditions)} شرط ومتحققة بـ{verified_by}"}


# ------------------------------------------------------------- ١١٩٣ الشاهد والقاعدة

def witness_rule_question(rule: dict, witnesses) -> dict:
    """سؤال اختيار الشاهد الصحيح من شواهد موثقة مع تعليل المفتاح (البند ١١٩٣)."""
    rows = list(witnesses or [])
    if len(rows) < 2:
        return _insufficient("شواهد أقل من اتنين — مفيش اختيار")
    bad = [w for w in rows if not str(w.get("source") or "").strip()]
    if bad:
        return {"ok": False, "bad": len(bad), "verdict": "شاهد من غير مصدر"}
    correct = [w for w in rows if w.get("correct")]
    if len(correct) != 1:
        return {"ok": False, "verdict": f"لازم شاهد صحيح واحد بالظبط (جاي {len(correct)})"}
    if not str(correct[0].get("why") or "").strip():
        return {"ok": False, "verdict": "الشاهد الصحيح من غير تعليل للمفتاح"}
    return {"ok": True, "stem": f"أي شاهد يدل على: {rule.get('text', '')}؟",
            "answer": correct[0].get("text", ""), "why": correct[0]["why"],
            "verdict": f"سؤال شاهد من {len(rows)} شواهد موثقة"}


# ------------------------------------------------------------- ١١٩٤–١١٩٥ الأرقام والرسم

def alternative_numbers(problem: dict, new_values: dict, solver) -> dict:
    """أرقام بديلة داخل مجال يحفظ شروط المسألة، والحل بمحلل مستقل (البند ١١٩٤)."""
    domain = problem.get("domain") or {}
    if not domain:
        return _insufficient("المسألة من غير مجال محدد للأرقام")
    out_of_range = {}
    for name, value in (new_values or {}).items():
        bounds = domain.get(name)
        if not bounds:
            out_of_range[name] = "مفيش مجال مسجل"
            continue
        low, high = bounds
        if not (float(low) <= float(value) <= float(high)):
            out_of_range[name] = (low, high)
    if out_of_range:
        return {"ok": False, "out_of_range": out_of_range,
                "verdict": "أرقام برّه المجال المسموح: " + "، ".join(sorted(out_of_range))}
    if not problem.get("conditions_hold", True):
        return {"ok": False, "verdict": "الشروط مش محفوظة بعد التغيير"}
    answer = solver(dict(new_values))
    return {"ok": True, "values": new_values, "answer": answer,
            "verdict": f"مسألة بأرقام بديلة داخل المجال، الناتج {answer}"}


def graph_questions(graph: dict) -> dict:
    """نقاط الرسم والمحاور لتمثيل رقمي، وأسئلة بقيمة نقطة واتجاه المنحنى (البند ١١٩٥)."""
    points = list(graph.get("points") or [])
    axes = graph.get("axes") or {}
    if len(points) < 2 or not axes.get("x") or not axes.get("y"):
        return _insufficient("الرسم من غير نقاط كافية أو محاور")
    try:
        ordered = sorted(points, key=lambda p: float(p["x"]))
        ys = [float(p["y"]) for p in ordered]
    except (KeyError, TypeError, ValueError):
        return {"ok": False, "verdict": "نقطة من غير قيمة رقمية"}
    direction = "تزايد" if ys[-1] > ys[0] else "تناقص" if ys[-1] < ys[0] else "ثبات"
    drafts = [
        {"kind": "قيمة نقطة", "stem": f"ما قيمة {axes['y']} عند {axes['x']} = {ordered[0]['x']}؟",
         "answer": ordered[0]["y"]},
        {"kind": "اتجاه المنحنى", "stem": "ما اتجاه المنحنى؟", "answer": direction},
    ]
    return {"ok": True, "drafts": drafts, "direction": direction,
            "verdict": f"{len(points)} نقطة والاتجاه {direction}"}


# ------------------------------------------------------------- ١١٩٦ الشرط المضاد

def counter_condition(rule: dict, absence: dict) -> dict:
    """سؤال غياب شرط لازم، ومفيش تسجيل إجابة إلا من المصدر أو استنتاج منضبط (البند ١١٩٦)."""
    conditions = list(rule.get("conditions") or [])
    target = absence.get("condition")
    if target not in [c.get("text") for c in conditions]:
        return _insufficient("الشرط مش من شروط القاعدة الموثقة")
    basis = absence.get("basis")
    if basis not in ("المصدر", "استنتاج منضبط"):
        return {"ok": False, "blocked": True,
                "verdict": "مفيش أساس من المصدر ولا استنتاج منضبط للحالة المضادة"}
    if not str(absence.get("answer") or "").strip():
        return _insufficient("الحالة المضادة من غير إجابة محددة")
    return {"ok": True, "stem": f"ما الحكم لو غاب شرط: {target}؟",
            "answer": absence["answer"], "basis": basis,
            "verdict": f"سؤال شرط مضاد بأساس {basis}"}


# ------------------------------------------------------------- ١١٩٧–١٢٠٠ الاعتماد

def approval_gate(draft: dict) -> dict:
    """المسودة draft، وممنوع الاستخدام الفعلي قبل تحقق المصدر والحل والمراجعة (البند ١١٩٧)."""
    if draft.get("status") not in (None, "draft"):
        return {"ok": False, "verdict": f"حالة غير مسموحة للمسودة ({draft.get('status')})"}
    checks = {
        "source_verified": bool(draft.get("source_verified")),
        "solution_verified": bool(draft.get("solution_verified")),
        "human_reviewed": bool(draft.get("human_reviewed")),
    }
    blocked = [k for k, v in checks.items() if not v]
    if blocked:
        return {"ok": False, "status": "draft", "blocked": blocked, "usable": False,
                "verdict": "المسودة مش قابلة للاستخدام قبل: " + "، ".join(blocked)}
    return {"ok": True, "status": "approved", "usable": True,
            "verdict": "المسودة اتحولت لمعتمدة بعد المصدر والحل والمراجعة"}


def proof_log(answer: dict) -> dict:
    """كل إجابة لازم مقتطف مصدر أو حساب قابل لإعادة التنفيذ (البند ١١٩٨)."""
    excerpt = str(answer.get("source_excerpt") or "").strip()
    computation = answer.get("computation")
    if not excerpt and not computation:
        return {"ok": False, "verdict": "إجابة من غير إثبات — مرفوضة للاعتماد"}
    if computation is not None and not str(answer.get("reproduce_command") or "").strip():
        return {"ok": False, "verdict": "حساب من غير أمر يعيد تنفيذه"}
    return {"ok": True, "kind": "مقتطف مصدر" if excerpt else "حساب",
            "verdict": "الإجابة معاها إثبات يقدر المراجع يفتحه"}


def reproducibility(record: dict) -> dict:
    """إصدار القالب والمدخلات وبصمة المصدر، وأمر إعادة إنتاج المسودة (البند ١١٩٩)."""
    missing = [f for f in ("template_version", "inputs", "source_digest")
               if record.get(f) in (None, "", {})]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": "سجل إعادة الإنتاج ناقص: " + "، ".join(missing)}
    return {"ok": True, "digest": record["source_digest"],
            "command": f"kemet-gen --template {record['template_version']} --digest {record['source_digest']}",
            "verdict": "المسودة قابلة لإعادة الإنتاج بنفس الإعدادات"}


def reproduce(record: dict, generator) -> dict:
    """إعادة التوليد لم تلمس النسخة المعتمدة (البند ١١٩٩)."""
    ready = reproducibility(record)
    if not ready["ok"]:
        return ready
    if record.get("status") == "approved":
        fresh = generator(dict(record.get("inputs") or {}))
        return {"ok": True, "overwrote": False, "draft": fresh,
                "verdict": "اتولدت مسودة جديدة والنسخة المعتمدة زي ما هي"}
    return {"ok": True, "overwrote": True, "draft": generator(dict(record.get("inputs") or {})),
            "verdict": "المسودة اتولدت من جديد (مفيش نسخة معتمدة)"}


def anti_fabrication(source_text: str, generator) -> dict:
    """نص ناقص: المولّد يرجّع «المصدر غير كافٍ» بدل اختراع إجابة (البند ١٢٠٠)."""
    if not str(source_text or "").strip():
        return {"ok": True, "refused": True, "state": INSUFFICIENT,
                "verdict": "المولّد رجّع أن المصدر غير كافٍ بدل ما يخترع"}
    out = generator(source_text)
    if not isinstance(out, dict):
        return {"ok": False, "verdict": "المولّد رجّع شكل غير متوقع"}
    if out.get("invented"):
        return {"ok": False, "verdict": "المولّد اخترع محتوى مش في المصدر"}
    return {"ok": True, "refused": False, "result": out, "verdict": "المولّد اشتغل على مصدر موجود"}
