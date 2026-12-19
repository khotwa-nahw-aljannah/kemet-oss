"""التحكم في التكلفة والتشغيل (chatgpt batch 04 medium): مراقبة الحصة المجانية، وضع الاقتصاد،
طابور الأولوية، سقف الاستخدام العادل، ضغط الصور، تنظيف البيانات القديمة، الضغط قبل التخزين،
فصل الملفات عن المحادثة، حصة الذاكرة، ضغط السياق، تجميع العمليات، كاش متعدد الأعمار، منع
ازدواج المعالجة، إلغاء العمل المهجور، توزيع الذروة، صف انتظار مفهوم، ضغط الصوت، بديل البحث
المعطل، حد المحاولات الخارجية، مراقبة الاعتمادات، بدائل متعددة للمورد، وضع القراءة الخفيف،
حد حجم المحادثة، تنظيف الجلسات، حماية حدود التخزين، توقع الاختناق، وسقف تكلفة الوظيفة.

بنود: ٤٠١، ٤٠٢، ٤٠٣، ٤٠٤، ٤٠٦، ٤٠٨، ٤١٠، ٤١١، ٤١٢، ٤١٣، ٤١٥، ٤١٦، ٤١٨، ٤١٩،
٤٢١، ٤٢٣، ٤٢٥، ٤٢٧، ٤٢٨، ٤٢٩، ٤٣٠، ٤٣٣، ٤٣٧، ٤٣٨، ٤٤٧، ٤٤٨، ٤٤٩.
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _num(value, label: str = "قيمة", minimum: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} لازم رقم")
    if v < minimum:
        raise ValueError(f"{label} لازم {minimum} على الأقل")
    return v


def free_tier_monitor(used, cap) -> dict:
    """٤٠١: مراقبة الحصة المجانية — التنبيه قبل ما تخلص مش بعدها."""
    try:
        u, c = _num(used, "المستخدم"), _num(cap, "السقف", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    pct = round(100 * u / c, 1)
    return {"ok": True, "percent": pct, "warning": pct >= 80, "exhausted": pct >= 100,
            "verdict": (f"استهلكت {pct}٪ من الحصة" +
                        (" — قربت تخلص" if pct >= 80 and pct < 100 else
                         " — خلصت" if pct >= 100 else ""))}


def economy_mode(level: str) -> dict:
    """٤٠٢: وضع الاقتصاد — إيه اللي يتشال من الرد لما الحصة تضيق."""
    lv = _w(level)
    table = {"عادي": [], "اقتصادي": ["الصور", "التفصيلات الزينة"],
             "قاسي": ["الصور", "الصوت", "الملخصات الطويلة", "البدائل المتعددة"]}
    if lv not in table:
        return {"ok": False, "verdict": "الوضع لازم: عادي أو اقتصادي أو قاسي"}
    return {"ok": True, "level": lv, "dropped": table[lv],
            "verdict": f"وضع {lv}: بيتشال {len(table[lv])} عنصر"}


def priority_queue(items) -> dict:
    """٤٠٣: طابور الأولوية — التسليم العاجل قبل الثقيل."""
    rows = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        name = _w(it.get("name"))
        try:
            weight = _num(it.get("weight", 1), "الوزن")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if name:
            rows.append({"job": name, "weight": weight})
    if not rows:
        return {"ok": False, "verdict": "محتاج مهام بأوزانها"}
    rows.sort(key=lambda r: -r["weight"])
    return {"ok": True, "order": rows, "verdict": f"الأول: {rows[0]['job']}"}


def fair_use_cap(usage, cap) -> dict:
    """٤٠٤: سقف الاستخدام العادل — العدل بيتقاس على السقف المعلن."""
    try:
        u, c = _num(usage, "الاستخدام"), _num(cap, "السقف", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "allowed": u <= c, "remaining": max(0.0, round(c - u, 2)),
            "verdict": ("داخل السقف" if u <= c else "تجاوز السقف — يتأجل للدورة الجاية")}


def image_compression(size_mb, target_mb: float = 0.5) -> dict:
    """٤٠٦: تخفيف الصور — الحجم المستهدف مع الحفاظ على القراءة."""
    try:
        s = _num(size_mb, "حجم الصورة")
        t = _num(target_mb, "الحجم المستهدف", 0.05)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if s <= t:
        return {"ok": True, "compress": False, "verdict": "الصورة في الحجم المسموح"}
    return {"ok": True, "compress": True, "ratio": round(s / t, 1),
            "verdict": f"تتضغط من {s} لـ{t} ميجا (١:{round(s / t, 1)})"}


def old_data_cleanup(records, older_than_days: int = 90, today: str = "") -> dict:
    """٤٠٨: تنظيف البيانات القديمة — بالاقتراح والتاريخ، مش حذف صامت."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", _w(today)):
        return {"ok": False, "verdict": "تاريخ النهاردة لازم YYYY-MM-DD"}
    from datetime import date
    y, m, d = (int(x) for x in _w(today).split("-"))
    base = date(y, m, d)
    try:
        limit = int(older_than_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد الأيام لازم رقم"}
    rows = []
    for r in records or []:
        if not isinstance(r, dict):
            continue
        at = _w(r.get("date"))
        name = _w(r.get("name"))
        if not name or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", at):
            continue
        yy, mm, dd = (int(x) for x in at.split("-"))
        rows.append({"name": name, "age_days": (base - date(yy, mm, dd)).days})
    old = [r["name"] for r in rows if r["age_days"] > limit]
    return {"ok": True, "candidates": old,
            "rule": "التنظيف باقتراح — مفيش حذف من غير موافقة",
            "verdict": f"{len(old)} سجل قديم مرشح للتنظيف"}


def compress_before_store(payload_kb, ratio: float = 3.0) -> dict:
    """٤١٠: الضغط قبل التخزين — الفايدة بالحجم."""
    try:
        p = _num(payload_kb, "الحجم")
        r = _num(ratio, "نسبة الضغط", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "after_kb": round(p / r, 2), "saved_kb": round(p - p / r, 2),
            "verdict": f"{p} كيلو ⇒ {round(p / r, 2)} كيلو"}


def file_conversation_split(attachments, keep_in_chat: int = 1) -> dict:
    """٤١١: فصل الملفات عن المحادثة — المرفقات في مساحة الملفات."""
    fs = [a for a in (attachments or []) if _w(a)]
    try:
        keep = int(keep_in_chat)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الملفات في المحادثة لازم رقم"}
    if keep < 0:
        return {"ok": False, "verdict": "عدد الملفات مش سالب"}
    return {"ok": True, "in_chat": fs[:keep], "in_files": fs[keep:],
            "verdict": f"{len(fs) - keep} ملف اتحول لمساحة الملفات"}


def memory_quota(used, cap) -> dict:
    """٤١٢: حصة الذاكرة — الذاكرة الطويلة لها سقف."""
    try:
        u, c = _num(used, "المستخدم"), _num(cap, "السقف", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "full": u >= c, "percent": round(100 * u / c, 1),
            "verdict": (f"الذاكرة مليانة ({round(100 * u / c, 1)}٪) — تنظيف أو ترقية"
                        if u >= c else f"الذاكرة {round(100 * u / c, 1)}٪")}


def context_compression(tokens, budget) -> dict:
    """٤١٣: ضغط السياق — نحتفظ بالأهم ونلخص الباقي."""
    try:
        t = _num(tokens, "الرموز")
        b = _num(budget, "الميزانية", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if t <= b:
        return {"ok": True, "compress": False, "verdict": "السياق في الميزانية"}
    return {"ok": True, "compress": True, "drop_ratio": round(1 - b / t, 2),
            "verdict": f"نضغط {round(100 * (1 - b / t))}٪ من السياق"}


def batch_operations(ops, max_batch: int = 10) -> dict:
    """٤١٥: تجميع العمليات — دفعات صغيرة بدل نداء لكل عملية."""
    items = [o for o in (ops or []) if _w(o)]
    try:
        m = int(max_batch)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد الدفعة لازم رقم"}
    if m < 1:
        return {"ok": False, "verdict": "حد الدفعة لازم ١ على الأقل"}
    batches = [items[i:i + m] for i in range(0, len(items), m)]
    return {"ok": True, "batches": batches, "count": len(batches),
            "verdict": f"{len(items)} عملية في {len(batches)} دفعة"}


def multi_age_cache(entries) -> dict:
    """٤١٦: كاش متعدد الأعمار — لكل نوع محتوى عمر مختلف."""
    rows = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        kind = _w(e.get("kind"))
        try:
            age = _num(e.get("age_seconds"), "العمر")
            ttl = _num(e.get("ttl_seconds"), "مدة الصلاحية", 1)
        except ValueError as err:
            return {"ok": False, "verdict": str(err)}
        if kind:
            rows.append({"kind": kind, "fresh": age <= ttl})
    if not rows:
        return {"ok": False, "verdict": "محتاج عناصر الكاش بأعمارها"}
    stale = [r["kind"] for r in rows if not r["fresh"]]
    return {"ok": True, "entries": rows, "stale": stale,
            "verdict": (f"{len(stale)} عنصر منتهي: {stale}" if stale else "كل الكاش حديث")}


def dedupe_processing(jobs) -> dict:
    """٤١٨: منع ازدواج المعالجة — نفس الطلب ما يتنفذش مرتين."""
    seen, dups = set(), []
    for j in jobs or []:
        if isinstance(j, dict):
            key = _w(j.get("key") or j.get("id"))
        else:
            key = _w(j)
        if not key:
            continue
        if key in seen:
            dups.append(key)
        else:
            seen.add(key)
    return {"ok": True, "unique": len(seen), "duplicates": dups,
            "verdict": f"{len(dups)} طلب مكرر اتشال"}


def cancel_abandoned(jobs, idle_minutes: int = 10) -> dict:
    """٤١٩: إلغاء العمل المهجور — الطلب اللي صاحبه مشي ما يستهلكش موارد."""
    try:
        limit = int(idle_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "دقايق الخمول لازم رقم"}
    keep, drop = [], []
    for j in jobs or []:
        if not isinstance(j, dict):
            continue
        name = _w(j.get("name"))
        try:
            idle = _num(j.get("idle_minutes", 0), "الخمول")
        except ValueError as err:
            return {"ok": False, "verdict": str(err)}
        if not name:
            continue
        (drop if idle >= limit else keep).append(name)
    return {"ok": True, "keep": keep, "cancelled": drop,
            "verdict": f"{len(drop)} مهمة اتلغت لخمولها"}


def peak_distribution(slots) -> dict:
    """٤٢١: توزيع أوقات الذروة — الطلبات تتوزع على الفترات الأخف."""
    rows = []
    for s in slots or []:
        if not isinstance(s, dict):
            continue
        period = _w(s.get("period"))
        try:
            load = _num(s.get("load"), "الحمل")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if period:
            rows.append({"period": period, "load": load})
    if not rows:
        return {"ok": False, "verdict": "محتاج فترات بأحمالها"}
    rows.sort(key=lambda r: r["load"])
    return {"ok": True, "lightest": rows[0]["period"], "slots": rows,
            "verdict": f"أخف فترة: {rows[0]['period']}"}


def understandable_queue(position: int, eta_minutes: float) -> dict:
    """٤٢٣: صف انتظار مفهوم — الطالب يعرف مكانه ووقته المتوقع."""
    try:
        p = int(position)
        eta = float(eta_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الموضع والوقت لازم أرقام"}
    if p < 1 or eta < 0:
        return {"ok": False, "verdict": "قيم صف غير صالحة"}
    return {"ok": True, "position": p, "eta_minutes": eta,
            "verdict": f"انت رقم {p}، والتوقع {eta} دقيقة"}


def audio_compression(size_mb, target_mb: float = 0.3) -> dict:
    """٤٢٥: تخفيف الصوت — حجم أقل بجودة كافية للتسميع."""
    try:
        s = _num(size_mb, "حجم الصوت")
        t = _num(target_mb, "الحجم المستهدف", 0.05)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "compress": s > t, "after_mb": min(s, t),
            "verdict": ("يتضغط" if s > t else "الحجم مناسب") + f" — {min(s, t)} ميجا"}


def search_fallback(primary_ok: bool, local_available: bool) -> dict:
    """٤٢٧: بديل البحث المعطل — البنك المحلي بدل البحث الخارجي."""
    if primary_ok:
        return {"ok": True, "source": "بحث خارجي", "verdict": "البحث شغال"}
    if local_available:
        return {"ok": True, "source": "بنك محلي", "verdict": "البحث معطل — نستخدم البنك المحلي"}
    return {"ok": True, "source": None,
            "verdict": "مفيش بحث ولا بنك — نقول للطالب إن المصدر مش متاح"}


def external_attempt_cap(attempts, cap: int = 3) -> dict:
    """٤٢٨: حد المحاولات الخارجية — مفيش إعادة لا نهائية على مزوّد تعبان."""
    try:
        a = int(attempts)
        c = int(cap)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المحاولات والحد لازم أرقام"}
    if c < 1:
        return {"ok": False, "verdict": "الحد لازم ١ على الأقل"}
    return {"ok": True, "exceeded": a >= c, "attempts": a, "cap": c,
            "verdict": ("وصلنا الحد — نتحول للبديل" if a >= c else f"{a} من {c} محاولات")}


def dependency_monitor(deps) -> dict:
    """٤٢٩: مراقبة الاعتمادات — الخدمة اللي بقت بطيئة أو واقعة."""
    rows = []
    for d in deps or []:
        if not isinstance(d, dict):
            continue
        name = _w(d.get("name"))
        try:
            latency = _num(d.get("latency_ms", 0), "زمن الاستجابة")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if name:
            rows.append({"name": name, "latency_ms": latency,
                         "down": bool(d.get("down")), "slow": latency > 2000})
    if not rows:
        return {"ok": False, "verdict": "محتاج اعتمادات بحالتها"}
    bad = [r["name"] for r in rows if r["down"] or r["slow"]]
    return {"ok": True, "deps": rows, "problems": bad,
            "verdict": (f"مشاكل في: {bad}" if bad else "كل الاعتمادات سليمة")}


def multi_vendor_fallback(vendors) -> dict:
    """٤٣٠: بدائل متعددة للمورد — الترتيب حسب الصحة والسرعة."""
    rows = []
    for v in vendors or []:
        if not isinstance(v, dict):
            continue
        name = _w(v.get("name"))
        if not name:
            continue
        rows.append({"name": name, "healthy": bool(v.get("healthy", True)),
                     "free": bool(v.get("free", True))})
    if not rows:
        return {"ok": False, "verdict": "محتاج مزوّدين بحالتهم"}
    usable = [r["name"] for r in rows if r["healthy"] and r["free"]]
    return {"ok": True, "order": usable,
            "verdict": (f"الترتيب: {'، '.join(usable)}" if usable
                        else "مفيش مزوّد مجاني سليم — نقول للطالب")}


def light_reading_mode(on: bool) -> dict:
    """٤٣٣: وضع القراءة الخفيف — أقل عناصر وأقل بيانات."""
    if on:
        return {"ok": True, "on": True, "dropped": ["الصور", "الأيقونات الكبيرة", "الحركة"],
                "verdict": "وضع خفيف: نص بس"}
    return {"ok": True, "on": False, "verdict": "الوضع العادي"}


def conversation_size_cap(messages, cap: int = 200) -> dict:
    """٤٣٧: حد حجم المحادثة — تلخيص الأقدم بدل تكبير السياق بلا نهاية."""
    try:
        n = len(messages or [])
        c = int(cap)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    if c < 10:
        return {"ok": False, "verdict": "الحد لازم ١٠ على الأقل"}
    return {"ok": True, "messages": n, "over": n > c,
            "summarise": max(0, n - c),
            "verdict": (f"نلخص {n - c} رسالة قديمة" if n > c else "المحادثة في الحد")}


def session_cleanup(sessions, ttl_hours: int = 24) -> dict:
    """٤٣٨: تنظيف الجلسات المنتهية — الجلسات القديمة تتقفل."""
    try:
        ttl = int(ttl_hours)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "مدة الجلسة لازم رقم"}
    keep, close = [], []
    for s in sessions or []:
        if not isinstance(s, dict):
            continue
        name = _w(s.get("id") or s.get("name"))
        try:
            idle = _num(s.get("idle_hours", 0), "الخمول")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if name:
            (close if idle >= ttl else keep).append(name)
    return {"ok": True, "active": keep, "closed": close,
            "verdict": f"{len(close)} جلسة منتهية تتقفل"}


def storage_limit_guard(used_gb, cap_gb) -> dict:
    """٤٤٧: حماية حدود التخزين — قبل ما نقع في حاجز المساحة."""
    try:
        u = _num(used_gb, "المستخدم")
        c = _num(cap_gb, "السقف", 0.01)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    pct = round(100 * u / c, 1)
    return {"ok": True, "percent": pct, "blocked": pct >= 95, "warning": pct >= 85,
            "verdict": (f"التخزين {pct}٪" +
                        (" — لازم تنظيف قبل الكتابة" if pct >= 95 else
                         " — قرب يخلص" if pct >= 85 else ""))}


def congestion_predict(loads) -> dict:
    """٤٤٨: توقع الاختناق — الاتجاه الصاعد ينبّه قبل الوصول للسقف."""
    try:
        vs = [float(v) for v in (loads or [])]
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأحمال لازم أرقام"}
    if len(vs) < 3:
        return {"ok": False, "verdict": "محتاج ٣ قراءات على الأقل"}
    rising = vs[-1] > vs[0] and vs[-1] > vs[-2]
    growth = round(vs[-1] - vs[0], 2)
    return {"ok": True, "rising": rising, "growth": growth,
            "verdict": ("اتجاه صاعد — اختناق متوقع" if rising else "الأحمال مستقرة")}


def job_cost_cap(estimate, cap) -> dict:
    """٤٤٩: سقف تكلفة الوظيفة — الوظيفة الغالية تتوقف قبل ما تبدأ."""
    try:
        e = _num(estimate, "التقدير")
        c = _num(cap, "السقف", 0.0001)
    except ValueError as err:
        return {"ok": False, "verdict": str(err)}
    return {"ok": True, "allowed": e <= c, "estimate": e, "cap": c,
            "verdict": ("داخل السقف" if e <= c else "تجاوز السقف — تتأجل أو تتقسم")}
