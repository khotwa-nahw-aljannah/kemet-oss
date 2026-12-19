"""واجبات المدرس: بطاقة الواجب، تفكيك الأجزاء، الإلزامي والاختياري، مصدر الإرسال، تأكيد النص، صيغة
التسليم، عدد الأسئلة، موعد المراجعة، التعديلات، التسليم الجزئي، تأكيد الاستلام، ربط التصحيح بالسؤال،
التصحيحات غير المفهومة، موعد التذكير، تمديد المهلة، مراجعة تنفيذ الملاحظة، نموذج الحل، أولوية
واجبين متعارضين، التقرير الأسبوعي، والواجب من صورة السبورة.

بنود دفعة ١٤ chatgpt (high): ١٩٠١–١٩٣٢.
"""
from __future__ import annotations

import re

OBLIGATION = ("إلزامي", "اختياري", "غير مؤكد")

CHANNELS = ("المدرس مباشرة", "منقول")

DELIVERY_FORMS = ("كراسة", "ورقة منفصلة", "ملف", "صورة")

ITEM_STATES = ("لم يبدأ", "قيد الحل", "سُلّم")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def homework_card(text: str, teacher: str, subject: str, received_at: str) -> dict:
    """١٩٠١: التكليف يُقسم أجزاء مستقلة مربوطة بالمدرس والمادة وتاريخ الاستلام."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا تكليف بلا نص"}
    for value, label in ((teacher, "المدرس"), (subject, "المادة"), (received_at, "تاريخ الاستلام")):
        if not str(value or "").strip():
            return {"ok": False, "reason": f"البطاقة تحتاج {label}"}
    return {"ok": True, "text": str(text).strip(), "teacher": str(teacher).strip(),
            "subject": str(subject).strip(), "received_at": str(received_at).strip()}


def split_items(text: str) -> dict:
    """١٩٠٣: البنود الفرعية تُستخرج مع الاحتفاظ بنص التعليمات الأصلي."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا تكليف بلا نص"}
    parts = [p.strip() for p in re.split(r"[؛\n]+|\s+و\s+سؤال", t) if p.strip()]
    if len(parts) < 2:
        return {"ok": False, "reason": "لا بنود متعددة في النص"}
    return {"ok": True, "items": parts, "original_text": t, "count": len(parts)}


def obligation(kind: str, stated: bool = True) -> dict:
    """١٩٠٤: الإلزام والاختيار بالوصف الصريح، وغير المؤكد يصير استفسارًا للمدرس."""
    k = str(kind or "").strip()
    if k not in OBLIGATION:
        return {"ok": False, "reason": "وصف إلزام غير معروف", "kind": k}
    if not stated:
        return {"ok": True, "kind": "غير مؤكد", "ask_teacher": True, "must_do": False}
    return {"ok": True, "kind": k, "ask_teacher": k == "غير مؤكد", "must_do": k == "إلزامي"}


def source_channel(channel: str, sender: str = "") -> dict:
    """١٩٠٥: قناة الاستلام والمرسل، والمنقول مفصول عن المستلم مباشرة."""
    c = str(channel or "").strip()
    if c not in CHANNELS:
        return {"ok": False, "reason": "قناة استلام غير معروفة", "channel": c}
    return {"ok": True, "channel": c, "sender": str(sender or "").strip() or None,
            "from_teacher": c == "المدرس مباشرة"}


def confirm_text(extracted: str, approved: bool) -> dict:
    """١٩٠٦: النص المستخرج يُعرض، والبنود لا تُنشأ قبل اعتماد الطالب."""
    if not str(extracted or "").strip():
        return {"ok": False, "reason": "لا نص مستخرج"}
    if not approved:
        return {"ok": True, "created": False, "needs_approval": True,
                "preview": str(extracted).strip()}
    return {"ok": True, "created": True, "text": str(extracted).strip()}


def delivery_form(form: str, detail: str = "") -> dict:
    """١٩٠٧: صيغة التسليم كما وردت، وتُعرض قبل الموعد."""
    f = str(form or "").strip()
    if f not in DELIVERY_FORMS:
        return {"ok": False, "reason": "صيغة تسليم غير معروفة", "form": f}
    return {"ok": True, "form": f, "detail": str(detail or "").strip() or None,
            "show_before_due": True}


def required_count(total_available: str, required: str) -> dict:
    """١٩٠٨: المطلوب تسليمه مفصول عن بقية الأسئلة المتاحة."""
    if not str(required or "").strip():
        return {"ok": False, "reason": "لا عدد مطلوب محدد"}
    try:
        r = int(str(required))
    except ValueError:
        return {"ok": False, "reason": "عدد غير صالح", "required": required}
    try:
        a = int(str(total_available))
    except ValueError:
        a = None
    if a is not None and r > a:
        return {"ok": False, "reason": "المطلوب أكثر من المتاح"}
    return {"ok": True, "required": r, "available": a,
            "separated": a is None or r < a}


def review_slot(date: str, questions: list = None) -> dict:
    """١٩١١: موعد مراجعة الواجب والأسئلة التي تحتاج إحضارًا."""
    if not str(date or "").strip():
        return {"ok": False, "reason": "المراجعة تحتاج موعدها"}
    return {"ok": True, "date": str(date).strip(),
            "questions": [str(q).strip() for q in (questions or []) if str(q).strip()]}


def detect_amendment(old_items: list, new_items: list) -> dict:
    """١٩١٢: البنود المضافة والمحذوفة والمعدلة بين التكليف وتعديله."""
    old = [str(o).strip() for o in (old_items or []) if str(o).strip()]
    new = [str(n).strip() for n in (new_items or []) if str(n).strip()]
    if not old or not new:
        return {"ok": False, "reason": "التعديل يحتاج النسختين"}
    on = [_norm(o) for o in old]
    nn = [_norm(n) for n in new]
    def _related(a: str, b: str) -> bool:
        ta, tb = set(_norm(a).split()), set(_norm(b).split())
        shared = len(ta & tb)
        return shared > 0 and 2 * shared > max(len(ta), len(tb))

    modified = [{"old": o, "new": n} for o, n in zip(old, new)
                if _norm(o) != _norm(n) and _related(o, n)]
    mod_old = [_norm(m["old"]) for m in modified]
    mod_new = [_norm(m["new"]) for m in modified]
    added = [n for n in new if _norm(n) not in on and _norm(n) not in mod_new]
    removed = [o for o in old if _norm(o) not in nn and _norm(o) not in mod_old]
    return {"ok": True, "added": added, "removed": removed, "modified": modified}


def partial_submission(items: list) -> dict:
    """١٩١٤: حالة كل بند على حدة، والواجب لا يُغلق كاملًا."""
    if not isinstance(items, list) or not items:
        return {"ok": False, "reason": "لا بنود للواجب"}
    submitted, pending = [], []
    for it in items:
        if not isinstance(it, dict):
            return {"ok": False, "reason": "بند غير مفهوم"}
        title = str(it.get("title", "")).strip()
        state = str(it.get("state", "")).strip()
        if not title or state not in ITEM_STATES:
            return {"ok": False, "reason": "بند بلا عنوان أو بحالة غير معروفة"}
        (submitted if state == "سُلّم" else pending).append(title)
    return {"ok": True, "submitted": submitted, "pending": pending,
            "closed": not pending}


def receipt(sent: bool, teacher_confirmed: bool, date: str = "") -> dict:
    """١٩١٥: «أُرسل» مفصول عن «أكد المدرس الاستلام»."""
    if not sent and teacher_confirmed:
        return {"ok": False, "reason": "لا تأكيد استلام قبل الإرسال"}
    return {"ok": True, "sent": bool(sent), "teacher_confirmed": bool(teacher_confirmed),
            "date": str(date or "").strip() or None}


def attach_correction(question_no: str, note: str, evidence: str = "") -> dict:
    """١٩١٦: تصحيح المدرس يُربط برقم السؤال مع موضعه."""
    if not str(question_no or "").strip() or not str(note or "").strip():
        return {"ok": False, "reason": "التصحيح يحتاج رقم السؤال ونصه"}
    return {"ok": True, "question_no": str(question_no).strip(), "note": str(note).strip(),
            "evidence": str(evidence or "").strip() or None}


def unclear_correction(note: str, question: str = "") -> dict:
    """١٩١٨: التعليق غير المفهوم يُجمع مع سؤال استفسار مقترح."""
    if not str(note or "").strip():
        return {"ok": False, "reason": "لا تعليق بلا نص"}
    return {"ok": True, "note": str(note).strip(),
            "suggested_question": str(question or "").strip()
            or "ممكن توضيح المقصود من هذا التعليق؟"}


def due_date(date: str, source: str) -> dict:
    """١٩٢١: الموعد المعتمد هو المكتوب أو المؤكد من المدرس، ومصدره يُعرض."""
    if not str(date or "").strip() or not str(source or "").strip():
        return {"ok": False, "reason": "الموعد يحتاج تاريخه ومصدره"}
    if _norm(source) not in (_norm("المدرس"), _norm("مكتوب في التكليف")):
        return {"ok": False, "reason": "مصدر موعد غير معتمد", "source": source}
    return {"ok": True, "date": str(date).strip(), "source": str(source).strip(),
            "default_used": False}


def extend_deadline(old: str, new: str, reason: str = "") -> dict:
    """١٩٢٢: الموعد القديم والجديد والسبب، والتنبيهات القديمة تُلغى."""
    if not str(old or "").strip() or not str(new or "").strip():
        return {"ok": False, "reason": "التمديد يحتاج الموعدين"}
    if _norm(old) == _norm(new):
        return {"ok": False, "reason": "لا تمديد بلا تغيير"}
    return {"ok": True, "old": str(old).strip(), "new": str(new).strip(),
            "reason": str(reason or "").strip() or None,
            "cancel_old_reminders": True, "create_new_reminders": True}


def follow_up(note: str, action: str, done: bool, reviewed_at: str = "") -> dict:
    """١٩٢٧: كل ملاحظة مربوطة بإجراء، وحالة تنفيذها وتاريخ مراجعتها."""
    if not str(note or "").strip() or not str(action or "").strip():
        return {"ok": False, "reason": "المتابعة تحتاج الملاحظة والإجراء"}
    return {"ok": True, "note": str(note).strip(), "action": str(action).strip(),
            "done": bool(done), "reviewed_at": str(reviewed_at or "").strip() or None}


def model_answer(text: str, source: str, questions: list = None) -> dict:
    """١٩٢٨: نموذج الحل يُضاف بمصدره ولا يستبدل إجابة الطالب."""
    if not str(text or "").strip() or not str(source or "").strip():
        return {"ok": False, "reason": "النموذج يحتاج نصه ومصدره"}
    return {"ok": True, "text": str(text).strip(), "source": str(source).strip(),
            "questions": [str(q).strip() for q in (questions or []) if str(q).strip()],
            "replaces_student_answer": False}


def clash_priority(first: dict, second: dict) -> dict:
    """١٩٣٠: التعارض يُعرض مع مصدر كل تكليف، ويُقترح السؤال لا الاختيار."""
    for h in (first, second):
        if not isinstance(h, dict) or not str(h.get("due", "")).strip() \
                or not str(h.get("source", "")).strip():
            return {"ok": False, "reason": "التعارض يحتاج موعد كل تكليف ومصدره"}
    same_day = _norm(first["due"]) == _norm(second["due"])
    return {"ok": True, "same_day": same_day,
            "suggestion": "اسأل المدرسين عن التعارض" if same_day else "لا تعارض",
            "drop_one": False}


def weekly_report(teacher: str, assignments: list) -> dict:
    """١٩٣١: تكليفات مدرس واحد في الأسبوع بحالتها وموعدها وعدد أجزائها."""
    if not str(teacher or "").strip():
        return {"ok": False, "reason": "التقرير يحتاج اسم المدرس"}
    rows = []
    for a in assignments or []:
        if not isinstance(a, dict):
            continue
        title = str(a.get("title", "")).strip()
        if not title:
            continue
        rows.append({"title": title, "state": str(a.get("state", "")).strip() or None,
                     "due": str(a.get("due", "")).strip() or None,
                     "parts": int(a.get("parts", 1) or 1)})
    return {"ok": True, "teacher": str(teacher).strip(), "count": len(rows), "rows": rows}


def board_photo(extracted: str, numbers: list = None, confirmed: bool = False) -> dict:
    """١٩٣٢: تعليمات صورة السبورة تُعرض مع الصورة قبل التسجيل."""
    if not str(extracted or "").strip():
        return {"ok": False, "reason": "لا تعليمات مستخرجة"}
    if not confirmed:
        return {"ok": True, "saved": False, "needs_review": True,
                "extracted": str(extracted).strip()}
    return {"ok": True, "saved": True, "extracted": str(extracted).strip(),
            "numbers": [str(n).strip() for n in (numbers or []) if str(n).strip()]}
