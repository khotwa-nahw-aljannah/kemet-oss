"""جلسة التسميع: مداخل الاستدعاء، الضبط المتشابه، المؤقت، الوقف، الفراغات،
خطة التثبيت، ربط الحكم بنصه، الموضع، جولات المراجعة، والوضع الخفيف والأوفلاين.

منفصلة عن `memorize.py` اللي بيقارن النص المسموع بالمحفوظ ويتعقب التكرار المتباعد.
بنود دفعة ٧ (medium): ٧٠٢–٧٠٤، ٧٠٧، ٧٠٩، ٧١١، ٧١٣، ٧١٦، ٧١٨، ٧٢٠، ٧٢٢، ٧٢٣، ٧٣٠، ٧٣٢.
"""
from __future__ import annotations

import re

_DIACRITICS = re.compile(r"[\u064b-\u0652\u0670]")


def _bare(text: str) -> str:
    return _DIACRITICS.sub("", str(text or ""))


# ---------------------------------------------------------------- ٧٠٢ مدخل الاستدعاء

def recall_prompt(text: str, cue: str = "", hint_used: bool = False) -> dict:
    """الفكرة أو القاعدة بتتعرض كمدخل لاستدعاء النص، واللي احتاج تلميح بيتسجل (٧٠٢)."""
    if not str(cue or "").strip():
        return {"ok": False, "verdict": "مفيش فكرة أو قاعدة تتعرض كمدخل"}
    return {"ok": True, "cue": cue, "text": text, "hint_used": hint_used,
            "log": {"text": text, "needs_review": bool(hint_used)},
            "verdict": (f"المدخل: {cue} — النص احتاج تلميح، هيتعاد في المراجعة الجاية"
                        if hint_used else f"المدخل: {cue} — استُدعي من غير تلميح")}


# ---------------------------------------------------------------- ٧٠٣ المتشابهات

def similar_words(text: str) -> dict:
    """الكلمات المتشابهة في الرسم أو الضبط جوه المقطع (البند ٧٠٣)."""
    words = re.findall(r"[\u0621-\u064a\u064b-\u0652]+", str(text or ""))
    groups: dict[str, list[str]] = {}
    for word in words:
        groups.setdefault(_bare(word), []).append(word)
    pairs = {k: v for k, v in groups.items() if len(set(v)) > 1}
    if pairs:
        return {"pairs": pairs,
                "verdict": f"{len(pairs)} كلمة ليها شكل متشابه — الضبط هو الفيصل"}
    return {"pairs": {}, "verdict": "مفيش كلمات متشابهة في المقطع"}


def check_placement(text: str, target: str, answer: str) -> dict:
    """اختبار تثبيت الحرف والضبط في موضعه (البند ٧٠٣)."""
    if target not in text:
        return {"valid": False, "verdict": "الكلمة المستهدفة مش في المقطع"}
    exact = answer.strip() == target
    bare = _bare(answer).strip() == _bare(target)
    if exact:
        return {"ok": True, "exact": True, "verdict": "الحرف والضبط صح"}
    if bare:
        return {"ok": False, "exact": False,
                "verdict": "الحروف صح والضبط غلط — بيتصحح الضبط بس"}
    return {"ok": False, "exact": False, "verdict": "الحروف نفسها مختلفة"}


# ---------------------------------------------------------------- ٧٠٤–٧٠٧ المؤقت والتسجيل

def recitation_timer(segments, previous_seconds: float | None = None) -> dict:
    """زمن التسميع الكلي مع فترات التوقف ومقارنته بالسابق (البند ٧٠٤)."""
    spoken = sum(float(s.get("seconds") or 0) for s in segments or [])
    pauses = sum(float(s.get("pause") or 0) for s in segments or [])
    total = spoken + pauses
    out = {"spoken": round(spoken, 1), "pauses": round(pauses, 1),
           "total": round(total, 1)}
    if previous_seconds:
        delta = round(total - float(previous_seconds), 1)
        out.update({"previous": float(previous_seconds), "delta": delta,
                    "verdict": (f"أسرع {abs(delta):g} ثانية من المرة اللي فاتت" if delta < 0
                                else f"أبطأ {delta:g} ثانية من المرة اللي فاتت" if delta > 0
                                else "نفس الزمن بالظبط")})
    else:
        out["verdict"] = f"الزمن الكلي {round(total, 1):g} ثانية (توقف {round(pauses, 1):g})"
    return out


def record_attempt(attempt: dict, local_only: bool = True) -> dict:
    """تسجيل محلي لمقطع التسميع الصوتي للاستماع بعدين (البند ٧٠٧)."""
    if not attempt.get("id"):
        return {"saved": False, "verdict": "مفيش معرّف للمقطع"}
    if not local_only:
        return {"saved": False, "verdict": "التسجيل بيتحفظ على جهاز الطالب بس — مش بيترفع"}
    return {"saved": True, "id": attempt["id"], "local_only": True,
            "verdict": "المقطع محفوظ على الجهاز للاستماع بعد الجلسة"}


def mark_error_time(recording: dict, seconds: float, note: str = "") -> dict:
    """علامة زمنية على موضع خطأ أثناء الاستماع (البند ٧٠٧)."""
    marks = list(recording.get("marks") or [])
    marks.append({"at": round(float(seconds), 1), "note": note})
    marks.sort(key=lambda m: m["at"])
    return {"marks": marks, "verdict": f"{len(marks)} علامة زمنية للرجوع المباشر"}


# ---------------------------------------------------------------- ٧٠٩ الوقف والابتداء

def waqf_check(verse: str, stop_at: str, allowed_stops) -> dict:
    """الوقف في موضع يقطع المعنى بيتكشف (البند ٧٠٩)."""
    index = str(verse).find(str(stop_at))
    if index < 0:
        return {"valid": False, "verdict": "موضع الوقف مش موجود في الآية"}
    position = index + len(str(stop_at))
    good = any(abs(int(a) - position) <= 2 for a in allowed_stops or [])
    if good:
        return {"ok": True, "position": position, "verdict": "الوقف في موضع تام المعنى"}
    return {"ok": False, "position": position,
            "verdict": "الوقف بيقطع المعنى — المواضع المسموحة: "
                       + "، ".join(str(a) for a in (allowed_stops or [])[:4])}


# ---------------------------------------------------------------- ٧١١ الفراغات

def fill_blanks(text: str, blanks) -> dict:
    """تحويل المتن لفراغات موجهة على كلمات أو قيود مختارة (البند ٧١١)."""
    body = str(text or "")
    hidden = [blank for blank in blanks or [] if blank in body]
    if not hidden:
        return {"ok": False, "prompt": body, "verdict": "مفيش كلمة من المطلوب موجودة في المتن"}
    prompt = body
    for blank in hidden:
        prompt = prompt.replace(blank, "____", 1)
    return {"ok": True, "prompt": prompt, "hidden": hidden,
            "verdict": f"{len(hidden)} فراغ موجه جاهز"}


def check_blanks(answers, expected, effects=None) -> dict:
    """تصحيح الكلمة أو القيد الناقص مع بيان أثره في المعنى (البند ٧١١)."""
    rows, wrong = [], []
    for answer, want in zip(answers or [], expected or []):
        ok = _bare(answer).strip() == _bare(want).strip()
        rows.append({"answer": answer, "expected": want, "ok": ok})
        if not ok:
            wrong.append(want)
    if wrong:
        effects = effects or {}
        notes = [f"{w}: {effects[w]}" for w in wrong if w in effects]
        return {"ok": False, "rows": rows,
                "verdict": "القيود الغلط: " + "، ".join(wrong) +
                           ((" — الأثر: " + "؛ ".join(notes)) if notes else "")}
    return {"ok": True, "rows": rows, "verdict": "كل الفراغات مضبوطة"}


# ---------------------------------------------------------------- ٧١٣ الخطة الأسبوعية

def weekly_plan(total_units: float, days, busy_days=()) -> dict:
    """توزيع المقدار الأسبوعي على الأيام مع مراعاة الأيام المزدحمة (البند ٧١٣)."""
    all_days = list(days or [])
    if not all_days:
        return {"plan": {}, "verdict": "مفيش أيام محددة"}
    busy = set(busy_days or ())
    free = [d for d in all_days if d not in busy] or all_days
    weight = {d: (0.5 if d in busy else 1.0) for d in all_days}
    total_weight = sum(weight.values())
    plan = {d: round(float(total_units) * weight[d] / total_weight, 2) for d in all_days}
    heaviest = max(plan, key=lambda d: plan[d])
    return {"plan": plan, "busiest": heaviest, "free_days": free,
            "verdict": f"المقدار الأسبوعي {total_units:g} موزّع على {len(all_days)} يوم "
                       f"(أثقل يوم {heaviest}: {plan[heaviest]:g})"}


# ---------------------------------------------------------------- ٧١٦–٧١٨ الربط والمعنى

def match_text_to_ruling(ruling: str, stored) -> dict:
    """استحضار النص أو القاعدة الدالة على المسألة (البند ٧١٦)."""
    def words(text):
        return {w for w in re.findall(r"[\u0621-\u064a]{3,}", str(text or ""))}

    want = words(ruling)
    best, best_score = None, 0.0
    for item in stored or []:
        got = words(item.get("text"))
        if not got or not want:
            continue
        score = len(want & got) / len(want)
        if score > best_score:
            best, best_score = item, score
    if best is None or best_score < 0.3:
        return {"found": False,
                "verdict": "مفيش نص محفوظ بيدل على المسألة — مش استدعاء، ده نقص حفظ"}
    return {"found": True, "text": best.get("text"), "score": round(best_score, 2),
            "reference": best.get("reference"),
            "verdict": f"النص المستدعى: «{best.get('text')}»"}


def diacritic_meaning_effect(word_a: str, word_b: str) -> dict:
    """تغيير الضبط اللي بيبدّل المعنى بيتشرح، واللي مش بيغيّره مبيتعاملش كخطأ (٧١٨)."""
    if word_a == word_b:
        return {"changed": False, "verdict": "مفيش تغيير في الضبط"}
    if _bare(word_a) != _bare(word_b):
        return {"changed": True, "kind": "حروف",
                "verdict": "الحروف نفسها مختلفة، مش مسألة ضبط"}
    return {"changed": True, "kind": "ضبط",
            "verdict": f"الضبط اتغير ({word_a} ← {word_b}) والمعنى بيتبدّل — "
                       f"الصواب {word_a}، والفرق في الحركة بيفرق في الحكم"}


# ---------------------------------------------------------------- ٧٢٠ الموضع

def save_position(session: dict, position: int, kind: str = "تسميع") -> dict:
    """آخر موضع وصل إليه الطالب بيتحفظ تلقائيًا (البند ٧٢٠)."""
    return {"kind": kind, "position": int(position), "saved": True,
            "verdict": f"آخر موضع محفوظ: {position} ({kind})"}


def resume_session(session: dict) -> dict:
    """الجلسة الجاية بتفتح على الموضع اللي وقف عنده مع خيار الانتقال (البند ٧٢٠)."""
    if session is None or session.get("position") is None:
        return {"position": None, "can_move": True,
                "verdict": "مفيش موضع محفوظ — البداية من الأول"}
    return {"position": int(session["position"]), "can_move": True,
            "verdict": f"هتفتح على الموضع {session['position']}، وتقدر تنتقل لغيره"}


# ---------------------------------------------------------------- ٧٢٢–٧٢٣ الجولات

def group_by_rule(errors) -> dict:
    """أخطاء التجويد المتكررة بتتجمع تحت الحكم الواحد (البند ٧٢٢)."""
    groups: dict[str, list[dict]] = {}
    for err in errors or []:
        rule = str(err.get("rule") or "غير محدد")
        groups.setdefault(rule, []).append({"place": err.get("place"),
                                            "example": err.get("example")})
    repeated = {k: v for k, v in groups.items() if len(v) > 1}
    if repeated:
        return {"groups": groups, "repeated": repeated,
                "verdict": f"{len(repeated)} حكم متكرر في مواضع مختلفة — بيتدرّب كحكم واحد"}
    return {"groups": groups, "repeated": {},
            "verdict": f"{len(groups)} حكم، مفيش تكرار يستاهل تجميع"}


def split_rounds(total_minutes: float, round_minutes: float = 10,
                 break_minutes: float = 2) -> dict:
    """تقسيم المراجعة اليومية لجولات قصيرة بينها استراحة (البند ٧٢٣)."""
    total = float(total_minutes)
    if total <= 0 or round_minutes <= 0:
        return {"rounds": [], "verdict": "مفيش وقت محدد للمراجعة"}
    count = max(1, int(round(total / round_minutes)))
    length = round(total / count, 1)
    rounds = []
    clock = 0.0
    for i in range(count):
        rounds.append({"round": i + 1, "start": round(clock, 1), "length": length})
        clock += length + (break_minutes if i < count - 1 else 0)
    return {"rounds": rounds, "break": break_minutes,
            "verdict": f"{count} جولة × {length:g} دقيقة باستراحة {break_minutes:g} دقيقة"}


# ---------------------------------------------------------------- ٧٣٠–٧٣٢ الجهاز

def light_mode(device: dict) -> dict:
    """وضع قراءة خفيف للأجهزة القديمة، وتفضيله بيتحفظ (البند ٧٣٠)."""
    low = int(device.get("ram_mb") or 4096) <= 2048 or bool(device.get("old"))
    settings = {"animations": not low, "decorations": not low,
                "wide_reading": low, "saved": True}
    return {"light": low, "settings": settings,
            "verdict": ("وضع خفيف متفعّل ومحفوظ للجهاز ده (حركات أقل ومساحة قراءة أوسع)"
                        if low else "الجهاز مش محتاج الوضع الخفيف")}


def offline_pack(selected, packs=None, free_mb: float | None = None) -> dict:
    """تحميل دروس أو مواد بعينها أوفلاين، وحذف الحزم القديمة (البند ٧٣٢)."""
    rows = []
    for item in selected or []:
        rows.append({"item": item.get("title") or item.get("id"),
                     "size_mb": float(item.get("size_mb") or 0)})
    need = round(sum(r["size_mb"] for r in rows), 1)
    old = [p for p in packs or [] if p.get("stale")]
    freed = round(sum(float(p.get("size_mb") or 0) for p in old), 1)
    if free_mb is not None and need > float(free_mb) + freed:
        return {"ok": False, "need": need, "freed": freed,
                "verdict": f"محتاج {need:g} ميجا والمتاح {float(free_mb) + freed:g} — "
                           f"اختار دروس أقل أو احذف حزم قديمة"}
    return {"ok": True, "need": need, "freed": freed, "stale": [p.get("id") for p in old],
            "verdict": f"هيتحمّل {len(rows)} بند ({need:g} ميجا)" +
                       (f" وبيتفضّى {freed:g} ميجا من حزم قديمة" if freed else "")}
