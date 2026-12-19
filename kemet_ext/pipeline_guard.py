"""حراسة مسار التصحيح: الصورة والنص المستخرج، وصول المرفقات، المراحل والاستئناف،
الرد الجزئي، الـJSON، تكرار الحفظ، المهل، المزوّد البديل، والقفل والكاش.

البنود ٨٤٢–٨٧٧ من دفعة ٧. القاعدة: مفيش تصحيح نهائي قبل اكتمال كل مرحلة والتحقق من مخرجها.
"""
from __future__ import annotations

import hashlib
import json
import re

from . import grading

UNDECIDED = "تعذر التقييم"


def _sha(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- ٨٤٢ القص من الحواف

def edge_crop_check(paper: dict, ink: dict, margin: float = 0.01) -> dict:
    """لو الحبر لامس حافة الورقة، فيه محتوى ممكن يكون مقصوص (البند ٨٤٢)."""
    edges = []
    for side in ("left", "top", "right", "bottom"):
        gap = float(ink.get(side, 0.0)) - float(paper.get(side, 0.0))
        if side in ("right", "bottom"):
            gap = float(paper.get(side, 1.0)) - float(ink.get(side, 1.0))
        if gap <= margin:
            edges.append(side)
    if edges:
        names = {"left": "الشمال", "top": "فوق", "right": "اليمين", "bottom": "تحت"}
        return {"cropped": True, "edges": [names[e] for e in edges],
                "verdict": "الحبر لامس حافة الورقة (" + "، ".join(names[e] for e in edges) +
                           ") — فيه احتمال محتوى مقصوص، السؤال بيتوقف"}
    return {"cropped": False, "edges": [], "verdict": "هوامش الورقة سليمة"}


# ---------------------------------------------------------------- ٨٤٤ تداخل الأسئلة

def assign_regions(answers, question_boxes) -> dict:
    """كل إجابة تتنسب لسؤالها حسب حدود منطقتها، والتداخل بيوقف النسبة (البند ٨٤٤)."""
    boxes = sorted(question_boxes or [], key=lambda b: float(b.get("top", 0)))
    overlaps = []
    for i in range(len(boxes) - 1):
        if float(boxes[i].get("bottom", 0)) > float(boxes[i + 1].get("top", 0)):
            overlaps.append((boxes[i].get("question"), boxes[i + 1].get("question")))
    assigned, unknown = [], []
    for answer in answers or []:
        y = float(answer.get("y", 0))
        hit = [b for b in boxes if float(b.get("top", 0)) <= y <= float(b.get("bottom", 0))]
        if len(hit) == 1:
            assigned.append({"answer": answer.get("text", ""), "question": hit[0].get("question")})
        elif hit:
            unknown.append({"answer": answer.get("text", ""),
                            "questions": [b.get("question") for b in hit]})
        else:
            unknown.append({"answer": answer.get("text", ""), "questions": []})
    if overlaps or unknown:
        return {"ok": False, "assigned": assigned, "ambiguous": unknown,
                "overlaps": overlaps,
                "verdict": ("مناطق الأسئلة متداخلة" if overlaps
                            else f"{len(unknown)} إجابة مش متحددة السؤال — مش هتتصحح")}
    return {"ok": True, "assigned": assigned, "ambiguous": [], "overlaps": [],
            "verdict": f"كل إجابة ({len(assigned)}) مربوطة بسؤالها"}


# ---------------------------------------------------------------- ٨٤٦ نسخة النص المستخرج

def ocr_snapshot(image_ref: str, region: dict, text: str) -> dict:
    """النص اللي اتقرأ من الصورة بيتحفظ مع مرجع الصورة والمنطقة (البند ٨٤٦)."""
    body = str(text or "")
    return {"image": image_ref, "region": dict(region or {}), "text": body,
            "sha256": _sha(body), "length": len(body)}


def snapshot_matches(snapshot: dict, text: str) -> dict:
    """هل النص المعروض هو نفسه اللي اتقرأ فعلًا؟"""
    same = _sha(text) == snapshot.get("sha256")
    return {"same": same, "verdict": ("النص المعروض مطابق للمقروء" if same
                                      else "النص اتغيّر بعد القراءة — لازم يتراجع من الصورة")}


# ---------------------------------------------------------------- ٨٤٩ رموز الرياضيات

_MATH_MARKS = {
    "أُس": ("^", "²", "³", "٤", "س²"),
    "جذر": ("√", "جذر"),
    "كسر": ("/", "÷", "على"),
}


def math_symbols_lost(image_marks, extracted: str) -> dict:
    """رمز ظاهر في الصورة وضايع في النص المستخرج = مش «غير موجود»، ده «مش متأكد» (٨٤٩)."""
    text = str(extracted or "")
    lost = [mark for mark in image_marks or [] if mark not in text]
    if lost:
        return {"lost": lost, "uncertain": True,
                "verdict": "رموز ظاهرة في الصورة مش في النص (" + "، ".join(lost) +
                           ") — البند مش متحسوم، مش غلط"}
    return {"lost": [], "uncertain": False, "verdict": "كل الرموز الظاهرة موجودة في النص"}


# ---------------------------------------------------------------- ٨٥١ وصول المرفقات

def attachment_receipt(expected, received) -> dict:
    """مفيش تصحيح قبل تأكيد وصول كل مرفق بحجمه (البند ٨٥١)."""
    got = {r.get("id"): r for r in received or []}
    missing, truncated = [], []
    for item in expected or []:
        row = got.get(item.get("id"))
        if row is None:
            missing.append(item.get("id"))
        elif item.get("size") is not None and row.get("size") is not None \
                and int(row["size"]) < int(item["size"]):
            truncated.append(item.get("id"))
    if missing or truncated:
        parts = []
        if missing:
            parts.append("مش واصل: " + "، ".join(missing))
        if truncated:
            parts.append("ناقص التحميل: " + "، ".join(truncated))
        return {"complete": False, "missing": missing, "truncated": truncated,
                "verdict": "؛ ".join(parts) + " — التصحيح مش هيبدأ"}
    return {"complete": True, "missing": [], "truncated": [],
            "verdict": f"كل المرفقات ({len(expected or [])}) وصلت كاملة"}


# ---------------------------------------------------------------- ٨٥٢–٨٥٦ المراحل والرد

STAGES = ("قراءة", "تحليل", "تحقق", "حفظ")


def stage_resume(history, failed_stage: str) -> dict:
    """الفشل في مرحلة ميعيدش المراحل اللي نجحت (البند ٨٥٢)."""
    done = [h.get("stage") for h in history or [] if h.get("ok")]
    known = failed_stage in STAGES
    resume_from = failed_stage if known else STAGES[0]
    return {"done": done, "resume_from": resume_from, "known_stage": known,
            "verdict": f"الاستئناف من مرحلة {resume_from}؛ "
                       f"{len(done)} مرحلة مكتملة مش هتتعاد"}


def response_state(state: str, items_done: int = 0, items_total: int = 0) -> dict:
    """الحالة «جارية» أو «جزئية» أو «نهائية»، والمجموع مايتعرضش قبل الاكتمال (البند ٨٥٣)."""
    known = {"جارية", "جزئية", "نهائية"}
    if state not in known:
        return {"state": "جزئية", "show_total": False,
                "verdict": f"حالة غير معروفة ({state}) — بتتعرض جزئية"}
    if state == "نهائية" and items_total and items_done < items_total:
        return {"state": "جزئية", "show_total": False,
                "verdict": f"معلنة نهائية و{items_done} من {items_total} بند بس — بترجع جزئية"}
    return {"state": state, "show_total": state == "نهائية",
            "verdict": {"جارية": "التصحيح جاري — مفيش مجموع",
                        "جزئية": "نتيجة جزئية — مفيش مجموع نهائي",
                        "نهائية": "نتيجة نهائية"}[state]}


REQUIRED_REPORT_FIELDS = ("attempt", "items", "score", "of", "curriculum")


def response_complete(payload: dict, required=REQUIRED_REPORT_FIELDS,
                      closing_marker: str = "}") -> dict:
    """التقرير مايتبعتش لو التوليد وقف قبل آخر حقل مطلوب (البند ٨٥٤)."""
    missing = [f for f in required if payload.get(f) in (None, "", [], {})]
    raw = payload.get("_raw")
    closed = True if raw is None else str(raw).rstrip().endswith(closing_marker)
    if missing or not closed:
        why = []
        if missing:
            why.append("ناقص: " + "، ".join(missing))
        if not closed:
            why.append("التوليد وقف قبل الإغلاق")
        return {"complete": False, "missing": missing, "closed": closed,
                "verdict": "؛ ".join(why) + " — التقرير مش هيتبعت"}
    return {"complete": True, "missing": [], "closed": True, "verdict": "التقرير كامل ومقفول"}


def resend_missing(sent_parts, all_parts) -> dict:
    """إعادة إرسال الأجزاء اللي موصلتش بس، من غير تكرار (البند ٨٥٥)."""
    sent = [int(x) for x in sent_parts or []]
    every = [int(x) for x in all_parts or []]
    missing = [x for x in every if x not in sent]
    dupes = [x for x in set(sent) if sent.count(x) > 1]
    return {"missing": missing, "duplicates": sorted(dupes),
            "verdict": (f"بيعيد إرسال {len(missing)} جزء ناقص بس: "
                        + "، ".join(str(m) for m in missing)) if missing
                       else "كل الأجزاء وصلت"}


def finish_reason(reason: str, tokens: int | None = None,
                  limit: int | None = None) -> dict:
    """انتهاء بسبب حد الرموز ≠ خطأ صريح، والناقص بس هو اللي بيتعاد (البند ٨٥٦)."""
    cut = str(reason or "") in ("length", "max_tokens", "طول")
    if cut:
        return {"cut": True, "regenerate": "الناقص فقط", "tokens": tokens, "limit": limit,
                "verdict": "التوليد وقف على حد الرموز — يعيد الجزء الناقص بس وفق المخطط"}
    return {"cut": False, "regenerate": None, "tokens": tokens, "limit": limit,
            "verdict": f"انتهاء طبيعي ({reason or 'غير مذكور'})"}


# ---------------------------------------------------------------- ٨٥٧–٨٦٠ الـJSON

def repair_json_keep_raw(raw: str) -> dict:
    """الإصلاح بيحتفظ بالنص الخام، ولو فشل الإصلاح الإجابة متضيعش (البند ٨٥٧)."""
    body = str(raw or "")
    frozen = {"raw": body, "sha256": _sha(body), "length": len(body)}
    try:
        parsed = grading.repair_json(body)
    except Exception:
        return {"ok": False, "raw": frozen, "payload": None,
                "verdict": "الإصلاح فشل — النص الخام محفوظ والإجابة مش ضايعة"}
    if not isinstance(parsed, dict):
        return {"ok": False, "raw": frozen, "payload": None,
                "verdict": "الإصلاح رجّع شكل غير متوقع — النص الخام محفوظ"}
    return {"ok": True, "raw": frozen, "payload": parsed,
            "verdict": "الإصلاح نجح والنص الخام محفوظ"}


def validate_grounding(payload: dict, known_ids, known_quotes=None) -> dict:
    """درجة أو اقتباس مش موجود في البيانات الأصلية = JSON مختلق (البند ٨٥٨)."""
    ids = set(known_ids or [])
    bad_ids = [i for i in payload.get("evidence_ids", []) or [] if i not in ids]
    bad_quotes = []
    if known_quotes is not None:
        pool = [str(q) for q in known_quotes]
        bad_quotes = [q for q in payload.get("quotes", []) or []
                      if not any(str(q) in p for p in pool)]
    if bad_ids or bad_quotes:
        parts = []
        if bad_ids:
            parts.append("مراجع مش موجودة: " + "، ".join(bad_ids))
        if bad_quotes:
            parts.append(f"{len(bad_quotes)} اقتباس مش من النص")
        return {"ok": False, "bad_ids": bad_ids, "bad_quotes": bad_quotes,
                "verdict": "؛ ".join(parts) + " — التقرير مرفوض"}
    return {"ok": True, "bad_ids": [], "bad_quotes": [],
            "verdict": "كل المراجع والاقتباسات موجودة في البيانات الأصلية"}


SCHEMA = {
    "attempt": str,
    "score": (int, float),
    "of": (int, float),
    "items": list,
}


def validate_schema(payload: dict, schema: dict | None = None) -> dict:
    """التحقق من الأنواع قبل الحفظ، مش بعده (البند ٨٥٩)."""
    rules = schema or SCHEMA
    problems = []
    for field, kind in rules.items():
        if field not in payload:
            problems.append(f"{field} ناقص")
            continue
        value = payload[field]
        if isinstance(value, bool) and kind is not bool:
            problems.append(f"{field} نوعه غلط")
        elif not isinstance(value, kind):
            want = ("/".join(k.__name__ for k in kind) if isinstance(kind, tuple)
                    else getattr(kind, "__name__", str(kind)))
            problems.append(f"{field} نوعه {type(value).__name__} مش {want}")
    if problems:
        return {"ok": False, "problems": problems,
                "verdict": "المخطط مرفوض: " + "؛ ".join(problems)}
    return {"ok": True, "problems": [], "verdict": "المخطط سليم"}


def json_consistency(payload: dict) -> dict:
    """حالة البند ودرجته وسببه لازم يتفقوا (البند ٨٦٠)."""
    problems = []
    for item in payload.get("items", []) or []:
        state = str(item.get("state") or "")
        score = item.get("score")
        reason = str(item.get("reason") or "")
        name = item.get("name") or item.get("item") or "بند"
        if state == "صحيحة" and score is not None and float(score) < float(item.get("max") or 1):
            problems.append(f"{name}: الحالة صحيحة والدرجة ناقصة")
        if state == "خاطئة" and score is not None and float(score) > 0:
            problems.append(f"{name}: الحالة خاطئة وفيه درجة")
        if score is not None and float(score) < float(item.get("max") or 1) and not reason:
            problems.append(f"{name}: خصم من غير سبب")
    if problems:
        return {"ok": False, "problems": problems,
                "verdict": "تناقض بين الحالة والدرجة والسبب: " + "؛ ".join(problems)}
    return {"ok": True, "problems": [], "verdict": "الحالة والدرجة والسبب متسقين"}


# ---------------------------------------------------------------- ٨٦١–٨٦٢ الحفظ والمهل

def idempotent_save(store: dict, task_id: str, payload: dict) -> dict:
    """إعادة الإرسال مينفعش تحفظ التقرير مرتين (البند ٨٦١)."""
    if task_id in store:
        same = store[task_id].get("sha256") == _sha(json.dumps(payload, sort_keys=True,
                                                             ensure_ascii=False))
        return {"saved": False, "duplicate": True, "same": same,
                "verdict": ("الطلب معاد ونفس الحمولة — مفيش حفظ تاني" if same
                            else "نفس المهمة بحمولة مختلفة — الحفظ مرفوض لحد المراجعة")}
    store[task_id] = {"payload": payload,
                      "sha256": _sha(json.dumps(payload, sort_keys=True, ensure_ascii=False))}
    return {"saved": True, "duplicate": False, "same": True, "verdict": "النتيجة اتحفظت مرة واحدة"}


DEFAULT_TIMEOUTS = {"قراءة": 30, "تحليل": 120, "تحقق": 60}


def stage_timeout(stage: str, timeouts: dict | None = None) -> dict:
    """مهلة مستقلة لكل مرحلة، والمرحلة اللي انتهت مهلتها بتتعاد لوحدها (البند ٨٦٢)."""
    table = dict(DEFAULT_TIMEOUTS)
    table.update(timeouts or {})
    if stage not in table:
        return {"stage": stage, "timeout": None, "known": False,
                "verdict": f"مفيش مهلة معرّفة للمرحلة {stage}"}
    return {"stage": stage, "timeout": table[stage], "known": True,
            "verdict": f"مهلة {stage}: {table[stage]} ثانية"}


def timeout_report(timeouts, stage: str) -> dict:
    """تسجيل المرحلة اللي انتهت مهلتها وإعادة تشغيلها بس."""
    if stage not in (timeouts or {}):
        return {"retry": [], "verdict": f"المرحلة {stage} مش موجودة في السجل"}
    failed = [s for s, info in timeouts.items() if info.get("timed_out")]
    return {"retry": [stage], "failed": failed,
            "verdict": f"المرحلة {stage} انتهت مهلتها — بتتعاد لوحدها، والباقي مش هيتلمس"}


# ---------------------------------------------------------------- ٨٦٤–٨٦٧ المزوّد

def provider_usable(response: dict, schema: dict | None = None) -> dict:
    """مزوّد متاح شبكيًا مش معناها بيرجّع نتيجة صالحة (البند ٨٦٤)."""
    if response.get("error"):
        return {"usable": False, "why": "خطأ في الرد", "verdict": f"المزوّد رجّع خطأ: {response['error']}"}
    body = response.get("payload")
    if not isinstance(body, dict):
        return {"usable": False, "why": "شكل غير متوقع", "verdict": "المزوّد رجّع رد مش قابل للاستخدام"}
    check = validate_schema(body, schema)
    return {"usable": check["ok"], "why": "" if check["ok"] else "مخالف للمخطط",
            "verdict": "المزوّد صالح للتصحيح" if check["ok"] else "المزوّد رجّع مخطط غلط"}


def same_rubric(outputs, rubric) -> dict:
    """كل المزوّدين لازم ياخدوا نفس مخطط التصحيح (البند ٨٦٦)."""
    want = [c.get("name") for c in rubric or []]
    diffs = []
    for name, payload in (outputs or {}).items():
        got = [c.get("name") for c in payload.get("criteria", []) or []]
        if got != want:
            diffs.append({"provider": name, "missing": [c for c in want if c not in got],
                          "extra": [c for c in got if c not in want]})
    if diffs:
        return {"same": False, "diffs": diffs,
                "verdict": "المعايير اختلفت بين المزوّدين — النتيجة مش قابلة للمقارنة"}
    return {"same": True, "diffs": [], "verdict": f"نفس المعايير ({len(want)}) على كل المزوّدين"}


def verify_alternative(result: dict, checks: dict) -> dict:
    """المزوّد البديل بينجح تقنيًا مش معناها نتيجته تتعتمد (البند ٨٦٧)."""
    failed = [name for name, ok in (checks or {}).items() if not ok]
    if failed:
        return {"accepted": False, "failed": failed,
                "verdict": "نتيجة المزوّد البديل مرفوضة: فشلت " + "، ".join(failed)}
    return {"accepted": True, "failed": [],
            "verdict": "نتيجة المزوّد البديل عدّت اختبارات الاتساق"}


# ---------------------------------------------------------------- ٨٦٨–٨٧٢ الحالة

def attempt_lock(active: dict, attempt_id: str) -> dict:
    """طلبين لنفس المحاولة: التاني بيستعيد الموجود مش بيعمل تصحيح جديد (البند ٨٦٨)."""
    if attempt_id in (active or {}):
        return {"reuse": active[attempt_id], "create": False,
                "verdict": f"فيه تصحيح شغال للمحاولة {attempt_id} — الطلب التاني بيستعيده"}
    return {"reuse": None, "create": True, "verdict": "مفيش تصحيح شغال — بيتعمل قفل جديد"}


def stuck_tasks(tasks, now: float, stale_after: float) -> dict:
    """المهمة اللي عدّت حد الركود بترجع قابلة للاستعادة (البند ٨٦٩)."""
    stuck = []
    for task in tasks or []:
        last = float(task.get("last_progress") or 0)
        if now - last > stale_after:
            stuck.append({"attempt": task.get("attempt"), "idle": round(now - last, 1)})
    if stuck:
        return {"stuck": stuck, "recoverable": True,
                "verdict": f"{len(stuck)} مهمة راكدة بترجع قابلة للاستعادة"}
    return {"stuck": [], "recoverable": False, "verdict": "مفيش مهام راكدة"}


TRANSITIONS = {
    "جديدة": {"قيد التنفيذ"},
    "قيد التنفيذ": {"مكتملة", "فاشلة"},
    "فاشلة": {"قيد التنفيذ"},
    "مكتملة": set(),
}


def transition_allowed(from_state: str, to_state: str) -> dict:
    """مفيش انتقال حالة غير منطقي زي فاشلة ← مكتملة على طول (البند ٨٧٠)."""
    allowed = TRANSITIONS.get(from_state)
    if allowed is None:
        return {"ok": False, "verdict": f"حالة مصدر غير معروفة: {from_state}"}
    if to_state not in allowed:
        return {"ok": False,
                "verdict": f"الانتقال من {from_state} لـ{to_state} مرفوض"}
    return {"ok": True, "verdict": f"الانتقال من {from_state} لـ{to_state} مسموح"}


def restore_unfinished(records) -> dict:
    """بعد إعادة التشغيل: المكتمل اللي موصلش بيتبعت تاني (البند ٨٧١)."""
    pending = [r for r in records or [] if r.get("state") == "مكتملة" and not r.get("sent")]
    return {"pending": pending, "count": len(pending),
            "verdict": (f"{len(pending)} نتيجة مكتملة موصلتش — بتستعيد وتبعت" if pending
                        else "مفيش نتائج مكتملة ضايعة")}


def persist_split(result: dict, db_ok: bool) -> dict:
    """التحليل بينجح والحفظ بيفشل: المخرج الصالح بيتحفظ للكتابة بعدين (البند ٨٧٢)."""
    if db_ok:
        return {"stored": True, "held": None, "verdict": "النتيجة اتثبتت في قاعدة البيانات"}
    return {"stored": False, "held": result,
            "verdict": "قاعدة البيانات مش متاحة — النتيجة محفوظة عندنا وجاهزة لإعادة التثبيت"}


# ---------------------------------------------------------------- ٨٧٣–٨٧٧ الكاش والاعتراض

def cache_valid(entry_version: str, current_version: str) -> dict:
    """نتيجة من نسخة قديمة من النموذج أو المنهج مش بتستخدم (البند ٨٧٣)."""
    if str(entry_version) != str(current_version):
        return {"valid": False, "verdict": f"النتيجة محسوبة على إصدار {entry_version} "
                                           f"والحالي {current_version} — بتبطل"}
    return {"valid": True, "verdict": "النتيجة على نفس الإصدار"}


def cache_key(question: str, answer: str, reference: str, rubric_version: str) -> str:
    """مفتاح الكاش بيشمل السؤال والإجابة والمرجع وإصدار التصحيح (البند ٨٧٤)."""
    raw = "|".join([str(question).strip(), str(answer).strip(),
                    str(reference).strip(), str(rubric_version).strip()])
    return _sha(raw)[:32]


def cache_collision(key_a: str, key_b: str) -> dict:
    return {"collision": key_a == key_b,
            "verdict": "مفتاحين متطابقين لحالتين مختلفتين — مرفوض" if key_a == key_b
                       else "المفتاحين مختلفين"}


def cache_store(store: dict, key: str, result: dict) -> dict:
    """مفيش تخزين لنتيجة ناقصة كأنها موثوقة (البند ٨٧٥)."""
    complete = result.get("state") == "نهائية" and result.get("validated") is True
    if not complete:
        return {"stored": False, "verdict": "النتيجة مش نهائية أو مش متحققة — بتتخزن مؤقتة بس"}
    store[key] = result
    return {"stored": True, "verdict": "النتيجة متحققة ونهائية — بتتخزن لإعادة الاستخدام"}


def appeal_scope(report: dict, item_id: str) -> dict:
    """الاعتراض على بند واحد بيعيد تقييم البند وأثره الحسابي بس (البند ٨٧٧)."""
    items = report.get("items") or []
    target = next((i for i in items if i.get("id") == item_id), None)
    if target is None:
        return {"found": False, "target": None, "recompute": [],
                "verdict": f"البند {item_id} مش موجود في التقرير"}
    others = [i for i in items if i.get("id") != item_id]
    before = float(report.get("score") or 0)
    after = before - float(target.get("score") or 0) + float(target.get("new_score") or target.get("score") or 0)
    return {"found": True, "target": target, "recompute": [item_id],
            "frozen": [i.get("id") for i in others],
            "score_before": before, "score_after": round(after, 4),
            "verdict": f"إعادة تقييم البند {item_id} بس؛ باقي {len(others)} بند مجمّد؛ "
                       f"المجموع {before:g} ← {round(after, 4):g}"}
