"""قائمة مراجعة اليوم: سقف ثابت، وحدة إنجاز، أمر «ماذا أراجع الآن»، استبدال مهمة غير مناسبة، مدة
الفراغ، منع التكرار، توازن المواد، وإعادة البناء بعد الغياب.

بنود دفعة ١٥ chatgpt (high): ٢٠١٦–٢٠٢٦.
"""
from __future__ import annotations

import re


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def daily_cap(items: list, cap) -> dict:
    """٢٠١٦: سقف يومي يختاره الطالب، والأعلى احتياجًا أولًا."""
    try:
        limit = _int(cap, "سقف", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    rows = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        title = str(it.get("title", "")).strip()
        try:
            need = float(it.get("need", 0))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "احتياج غير صالح"}
        if title:
            rows.append({"title": title, "need": need})
    if not rows:
        return {"ok": False, "reason": "لا عناصر مستحقة"}
    rows.sort(key=lambda r: -r["need"])
    return {"ok": True, "cap": limit,
            "today": [r["title"] for r in rows[:limit]],
            "postponed": [r["title"] for r in rows[limit:]],
            "by_priority": True}


def task_unit(title: str, output: str) -> dict:
    """٢٠١٧: كل مهمة بمخرج واضح، ولا تُعد مكتملة قبل محاولة ونتيجة."""
    if not str(title or "").strip() or not str(output or "").strip():
        return {"ok": False, "reason": "المهمة تحتاج عنوانها ومخرجها"}
    return {"ok": True, "title": str(title).strip(), "output": str(output).strip(),
            "complete_only_after_attempt": True}


def next_task(queue: list) -> dict:
    """٢٠١٨: أمر «ماذا أراجع الآن» يعيد أول عنصر قابل للتنفيذ."""
    if not isinstance(queue, list) or not queue:
        return {"ok": False, "reason": "لا عناصر مستحقة"}
    first = queue[0]
    if not isinstance(first, dict) or not str(first.get("title", "")).strip():
        return {"ok": False, "reason": "عنصر غير صالح في القائمة"}
    return {"ok": True, "task": str(first["title"]).strip(),
            "question": str(first.get("question", "")).strip() or None,
            "minutes": first.get("minutes"), "record_button": True}


def skip_task(task: dict, reason: str, queue: list) -> dict:
    """٢٠١٩: تخطٍ مؤقت مع بديل أقصر، والمؤجلة لا تُسقط."""
    if not isinstance(task, dict) or not str(task.get("title", "")).strip():
        return {"ok": False, "reason": "التخطي يحتاج المهمة"}
    alternatives = []
    try:
        current = int(task.get("minutes") or 0)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "مدة غير صالحة"}
    for q in queue or []:
        if not isinstance(q, dict):
            continue
        title = str(q.get("title", "")).strip()
        try:
            m = int(q.get("minutes") or 0)
        except (TypeError, ValueError):
            continue
        if title and 0 < m < current:
            alternatives.append({"title": title, "minutes": m})
    alternatives.sort(key=lambda a: a["minutes"])
    return {"ok": True, "skipped": str(task["title"]).strip(),
            "reason": str(reason or "").strip() or None,
            "alternative": alternatives[0] if alternatives else None,
            "postponed_kept": True}


def fit_free_minutes(queue: list, available_minutes) -> dict:
    """٢٠٢٠: عنصر يكتمل داخل المدة المتاحة مع زمن الإجابة والتصحيح."""
    try:
        available = _int(available_minutes, "دقيقة متاحة", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    for q in queue or []:
        if not isinstance(q, dict):
            continue
        title = str(q.get("title", "")).strip()
        try:
            minutes = int(q.get("minutes") or 0)
            overhead = int(q.get("overhead", 2))
        except (TypeError, ValueError):
            continue
        if title and minutes > 0 and minutes + overhead <= available:
            return {"ok": True, "task": title, "minutes": minutes,
                    "total_with_correction": minutes + overhead}
    return {"ok": False, "reason": "لا مهمة تكتمل في هذه المدة"}


def dedupe_by_lesson(items: list) -> dict:
    """٢٠٢٢: الدرس لا يتكرر، والأجزاء المستحقة تُجمع في بطاقة واحدة."""
    cards = {}
    for it in items or []:
        if not isinstance(it, dict):
            continue
        lesson = str(it.get("lesson", "")).strip()
        part = str(it.get("part", "")).strip()
        if lesson:
            cards.setdefault(lesson, [])
            if part and part not in cards[lesson]:
                cards[lesson].append(part)
    if not cards:
        return {"ok": False, "reason": "لا عناصر في القائمة"}
    return {"ok": True, "cards": [{"lesson": k, "parts": v} for k, v in cards.items()],
            "duplicates_removed": True}


def balance_subjects(items: list, max_share: float = 0.5) -> dict:
    """٢٠٢٣: حد أقصى لحصة المادة من القائمة مع استثناء العناصر الحرجة."""
    if not isinstance(items, list) or not items:
        return {"ok": False, "reason": "لا عناصر في القائمة"}
    if not 0 < max_share <= 1:
        return {"ok": False, "reason": "حصة غير صالحة"}
    counts = {}
    critical = []
    for it in items:
        if not isinstance(it, dict):
            continue
        subject = str(it.get("subject", "")).strip()
        title = str(it.get("title", "")).strip()
        if it.get("critical"):
            critical.append(title)
        if subject:
            counts[subject] = counts.get(subject, 0) + 1
    total = sum(counts.values())
    if not total:
        return {"ok": False, "reason": "لا مواد في القائمة"}
    dominant = max(counts, key=counts.get)
    share = counts[dominant] / total
    return {"ok": True, "share": round(share, 2), "dominant": dominant,
            "over_limit": share > max_share, "critical_exempt": critical}


def rebuild_after_absence(backlog: list, max_items: int = 5) -> dict:
    """٢٠٢٦: بعد الغياب تُختار أعلى العناصر خطورة ويُؤجل الباقي تدريجيًا."""
    try:
        limit = _int(max_items, "عدد", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    rows = []
    for b in backlog or []:
        if not isinstance(b, dict):
            continue
        title = str(b.get("title", "")).strip()
        try:
            risk = float(b.get("risk", 0))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "خطورة غير صالحة"}
        if title:
            rows.append({"title": title, "risk": risk})
    if not rows:
        return {"ok": False, "reason": "لا متراكمات"}
    rows.sort(key=lambda r: -r["risk"])
    return {"ok": True, "today": [r["title"] for r in rows[:limit]],
            "gradual": [r["title"] for r in rows[limit:]],
            "backlog_size": len(rows)}
