"""تشغيل الخدمة (chatgpt batch 04 medium): النظام النصي للطوارئ، معالجة الصور المؤجلة، تقليل
السجلات، الردود الثابتة، تشارك النتائج العامة، تدوير العمال، النمو التدريجي، حصة الذاكرة العادلة،
مكتبة الأدوات المحلية، ذاكرة النماذج المحلية، تقسيم درجات الخدمة، الرسائل المجمعة، ضغط الردود
المتعددة، تخزين الوسائط المؤقت، ترشيد الاستعلامات، القراءة المجمعة، توفير الاتصالات، التخزين
الثابت للأصول، فصل المهام الثقيلة، الصيانة الصامتة، خطة استرجاع البيانات، الاستعادة الانتقائية،
واختبار المئة ضعف.

بنود: ٤٠٥، ٤٠٧، ٤٠٩، ٤١٤، ٤١٧، ٤٢٠، ٤٢٢، ٤٢٤، ٤٢٦، ٤٣١، ٤٣٢، ٤٣٤، ٤٣٥، ٤٣٦، ٤٣٩،
٤٤٠، ٤٤١، ٤٤٢، ٤٤٣، ٤٤٤، ٤٤٥، ٤٤٦، ٤٥٠.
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


def text_emergency(channels) -> dict:
    """٤٠٥: نظام الطوارئ النصي — النص بيعدّي لما الصور والصوت يفشلوا."""
    cs = [c for c in (channels or []) if _w(c)]
    if not cs:
        return {"ok": False, "verdict": "محتاج القنوات المتاحة"}
    usable = [c for c in cs if c in ("نص", "رسائل قصيرة", "واتساب نصي")]
    return {"ok": True, "usable": usable,
            "verdict": (f"الطوارئ النصي شغال على: {'، '.join(usable)}" if usable
                        else "مفيش قناة نصية — نقول للطالب إن الخدمة متعطلة")}


def deferred_images(queue, offline: bool = False) -> dict:
    """٤٠٧: معالجة الصور المؤجلة — الصور تستنى لحد ما النت يتحسن."""
    qs = [q for q in (queue or []) if _w(q)]
    if not qs:
        return {"ok": False, "verdict": "مفيش صور في الطابور"}
    if offline:
        return {"ok": True, "deferred": qs, "now": [],
                "verdict": f"{len(qs)} صورة مؤجلة لحد ما النت يرجع"}
    return {"ok": True, "deferred": [], "now": qs,
            "verdict": f"{len(qs)} صورة تتعالج دلوقتي"}


def log_reduction(levels) -> dict:
    """٤٠٩: تقليل السجلات — نسجل المهم بس."""
    lv = [l for l in (levels or []) if _w(l)]
    if not lv:
        return {"ok": False, "verdict": "محتاج مستويات السجلات"}
    drop = [l for l in lv if l in ("debug", "trace")]
    keep = [l for l in lv if l not in drop]
    return {"ok": True, "keep": keep, "dropped": drop,
            "verdict": f"نسجل {len(keep)} مستوى ونشيل {len(drop)}"}


def static_replies(templates) -> dict:
    """٤١٤: الردود الثابتة — ردود جاهزة للحالات المتكررة بدل توليد كل مرة."""
    if not isinstance(templates, dict) or not templates:
        return {"ok": False, "verdict": "محتاج قوالب الردود"}
    clean = {_w(k): _w(v) for k, v in templates.items() if _w(k) and _w(v)}
    if not clean:
        return {"ok": False, "verdict": "القوالب فاضية"}
    return {"ok": True, "templates": clean, "count": len(clean),
            "verdict": f"{len(clean)} رد ثابت جاهز"}


def shared_results(results, public: bool = False) -> dict:
    """٤١٧: تشارك النتائج العامة — النتيجة تتشارك لو مش فيها بيانات الطالب."""
    if not isinstance(results, dict) or not results:
        return {"ok": False, "verdict": "محتاج النتيجة"}
    personal = [k for k in results if k in ("student_name", "grades", "phone", "email")]
    if personal and not public:
        return {"ok": True, "shareable": False, "personal_fields": personal,
                "verdict": "النتيجة فيها بيانات طالب — مش تتشارك"}
    return {"ok": True, "shareable": True, "fields": list(results),
            "verdict": "النتيجة عامة وتتشارك"}


def worker_rotation(workers, load) -> dict:
    """٤٢٠: تدوير العمال — الحمل يتوزع بدل ما عامل واحد يتخنق."""
    ws = [w for w in (workers or []) if _w(w)]
    if not ws:
        return {"ok": False, "verdict": "محتاج العمال"}
    try:
        l = _num(load, "الحمل")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    per = round(l / len(ws), 2)
    return {"ok": True, "workers": ws, "per_worker": per,
            "verdict": f"{l} حمل على {len(ws)} عامل = {per} لكل واحد"}


def gradual_growth(current, target, step_pct: float = 20.0) -> dict:
    """٤٢٢: النمو التدريجي — الزيادة على مراحل مش مرة واحدة."""
    try:
        c = _num(current, "الحالي")
        t = _num(target, "المستهدف")
        st = _num(step_pct, "نسبة الزيادة", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if t <= c:
        return {"ok": True, "steps": 0, "verdict": "المستهدف مش أكبر من الحالي"}
    nxt = min(t, round(c * (1 + st / 100), 2))
    steps = 0
    cur = c
    while cur < t:
        cur = min(t, cur * (1 + st / 100))
        steps += 1
        if steps > 100:
            break
    return {"ok": True, "next_step": nxt, "steps": steps,
            "verdict": f"الزيادة على {steps} مرحلة، أولها {nxt}"}


def fair_memory_share(users, cap) -> dict:
    """٤٢٤: حصة عادلة للذاكرة — كل مستخدم له نصيب متساوي من السقف."""
    us = [u for u in (users or []) if _w(u)]
    try:
        c = _num(cap, "السقف", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    if not us:
        return {"ok": False, "verdict": "محتاج المستخدمين"}
    return {"ok": True, "per_user": round(c / len(us), 2), "users": len(us),
            "verdict": f"{round(c / len(us), 2)} لكل مستخدم من {c}"}


def local_tool_library(tools, offline: bool = True) -> dict:
    """٤٢٦: مكتبة الأدوات المحلية — أدوات شغالة بلا إنترنت."""
    ts = []
    for t in tools or []:
        if isinstance(t, dict):
            name = _w(t.get("name"))
            local = bool(t.get("local", False))
        else:
            name, local = _w(t), False
        if name:
            ts.append({"tool": name, "local": local})
    if not ts:
        return {"ok": False, "verdict": "محتاج الأدوات"}
    usable = [t["tool"] for t in ts if t["local"]] if offline else [t["tool"] for t in ts]
    return {"ok": True, "usable": usable,
            "verdict": f"{len(usable)} أداة متاحة" + (" أوفلاين" if offline else "")}


def local_model_memory(available_mb, needed_mb) -> dict:
    """٤٣١: ذاكرة النماذج المحلية — الموديل ما يتشغّلش لو الذاكرة مش كفاية."""
    try:
        a = _num(available_mb, "الذاكرة المتاحة")
        n = _num(needed_mb, "المطلوبة", 1)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "fits": a >= n, "available": a, "needed": n,
            "verdict": ("الموديل بيتشغّل" if a >= n
                        else f"ناقص {round(n - a)} ميجا — نستخدم مزوّد خارجي")}


def service_tiers(tier: str) -> dict:
    """٤٣٢: تقسيم درجات الخدمة — كل درجة بحدودها."""
    t = _w(tier)
    table = {"مجاني": {"requests_per_hour": 20, "images": False, "voice": False},
             "أساسي": {"requests_per_hour": 100, "images": True, "voice": False},
             "كامل": {"requests_per_hour": 500, "images": True, "voice": True}}
    if t not in table:
        return {"ok": False, "verdict": "الدرجة لازم: مجاني أو أساسي أو كامل"}
    return {"ok": True, "tier": t, "limits": table[t],
            "verdict": f"درجة {t}: {table[t]['requests_per_hour']} طلب/ساعة"}


def batched_messages(items, max_batch: int = 5) -> dict:
    """٤٣٤: رسائل مجمعة — الرسائل القصيرة المتتابعة تتبعت مرة واحدة."""
    xs = [x for x in (items or []) if _w(x)]
    try:
        m = int(max_batch)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد الدفعة لازم رقم"}
    if m < 1:
        return {"ok": False, "verdict": "حد الدفعة لازم ١ على الأقل"}
    batches = [xs[i:i + m] for i in range(0, len(xs), m)]
    return {"ok": True, "batches": batches, "count": len(batches),
            "verdict": f"{len(xs)} رسالة في {len(batches)} دفعة"}


def compress_replies(replies, max_chars: int = 400) -> dict:
    """٤٣٥: ضغط الردود المتعددة — دمج الردود في رد واحد قصير."""
    rs = [_w(r) for r in (replies or []) if _w(r)]
    try:
        m = int(max_chars)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد الحروف لازم رقم"}
    if not rs:
        return {"ok": False, "verdict": "مفيش ردود"}
    joined = " | ".join(rs)
    if len(joined) <= m:
        return {"ok": True, "reply": joined, "trimmed": False,
                "verdict": f"رد واحد بـ{len(joined)} حرف"}
    cut = joined[:m].rsplit(" ", 1)[0]
    return {"ok": True, "reply": cut + "…", "trimmed": True,
            "verdict": f"اتدمج واتقصّر لـ{m} حرف"}


def media_cache(media, hits) -> dict:
    """٤٣٦: تخزين مؤقت للوسائط — الوسائط المتكررة تتحفظ مرة."""
    ms = [_w(m) for m in (media or []) if _w(m)]
    if not ms:
        return {"ok": False, "verdict": "مفيش وسائط"}
    try:
        h = _num(hits, "مرات الاستخدام")
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    return {"ok": True, "cache": bool(h >= 2), "media": ms,
            "verdict": ("تتحفظ في الكاش" if h >= 2 else "تتحمل كل مرة — مش متكررة")}


def query_thrift(queries, max_queries: int = 10) -> dict:
    """٤٣٩: ترشيد الاستعلامات — تقليل الاستعلامات لنفس النتيجة."""
    qs = [q for q in (queries or []) if _w(q)]
    try:
        m = int(max_queries)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الحد لازم رقم"}
    unique = list(dict.fromkeys(qs))
    return {"ok": True, "before": len(qs), "after": len(unique),
            "over": len(unique) > m,
            "verdict": f"{len(qs)} استعلام ⇒ {len(unique)} بعد الترشيد"}


def batched_reads(reads, max_batch: int = 10) -> dict:
    """٤٤٠: قراءة مجمعة — قراءة واحدة لمجموعة عناصر."""
    rs = [r for r in (reads or []) if _w(r)]
    try:
        m = int(max_batch)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حد الدفعة لازم رقم"}
    if m < 1:
        return {"ok": False, "verdict": "حد الدفعة لازم ١ على الأقل"}
    batches = [rs[i:i + m] for i in range(0, len(rs), m)]
    return {"ok": True, "batches": len(batches), "items": len(rs),
            "verdict": f"{len(rs)} عنصر في {len(batches)} قراءة"}


def connection_savings(persistent: bool, requests: int) -> dict:
    """٤٤١: توفير الاتصالات — اتصال دائم بدل اتصال لكل طلب."""
    try:
        r = int(requests)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الطلبات لازم رقم"}
    if r < 1:
        return {"ok": False, "verdict": "عدد الطلبات لازم موجب"}
    saved = r - 1 if persistent else 0
    return {"ok": True, "persistent": bool(persistent), "saved_connections": saved,
            "verdict": (f"اتصال دائم يوفر {saved} اتصال" if persistent
                        else "اتصال لكل طلب — مفيش توفير")}


def static_assets(assets) -> dict:
    """٤٤٢: تخزين ثابت للأصول — الأصول الثابتة تتحفظ مرة وتتكاش."""
    as_ = [_w(a) for a in (assets or []) if _w(a)]
    if not as_:
        return {"ok": False, "verdict": "مفيش أصول"}
    return {"ok": True, "static": as_, "count": len(as_),
            "verdict": f"{len(as_)} أصل ثابت يتكاش"}


def heavy_task_separation(tasks) -> dict:
    """٤٤٣: فصل المهام الثقيلة — الثقيل على مسار منفصل عشان مايعطلش الردود."""
    heavy, light = [], []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        name = _w(t.get("name"))
        try:
            sec = _num(t.get("seconds", 0), "زمن المهمة")
        except ValueError as e:
            return {"ok": False, "verdict": str(e)}
        if not name:
            continue
        (heavy if sec > 10 else light).append(name)
    if not heavy and not light:
        return {"ok": False, "verdict": "محتاج مهام بأزمنتها"}
    return {"ok": True, "heavy": heavy, "light": light,
            "verdict": f"{len(heavy)} مهمة ثقيلة على مسار منفصل"}


def silent_maintenance(window: str, users_active: int = 0) -> dict:
    """٤٤٤: صيانة صامتة — الصيانة في وقت مفيش فيه استخدام."""
    w = _w(window)
    if not w:
        return {"ok": False, "verdict": "محتاج نافذة الصيانة"}
    try:
        u = int(users_active)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد المستخدمين لازم رقم"}
    return {"ok": True, "window": w, "safe": u == 0,
            "verdict": (f"صيانة صامتة في {w}" if u == 0
                        else f"فيه {u} مستخدم نشط — نأجل الصيانة")}


def recovery_plan(backup_at: str, rpo_hours: float = 24.0) -> dict:
    """٤٤٥: خطة استرجاع البيانات — آخر نسخة والفاقد المتوقع."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", _w(backup_at)):
        return {"ok": False, "verdict": "تاريخ النسخة لازم YYYY-MM-DD"}
    try:
        rpo = float(rpo_hours)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "مدة الفاقد لازم رقم"}
    if rpo <= 0:
        return {"ok": False, "verdict": "مدة الفاقد لازم موجبة"}
    return {"ok": True, "backup_at": _w(backup_at), "rpo_hours": rpo,
            "verdict": f"نرجع لنسخة {_w(backup_at)} وفاقد أقصى {rpo} ساعة"}


def selective_restore(items, critical=None) -> dict:
    """٤٤٦: الاستعادة الانتقائية — الأولوية للأهم عند ضيق الوقت."""
    its = [i for i in (items or []) if _w(i)]
    if not its:
        return {"ok": False, "verdict": "محتاج عناصر الاستعادة"}
    crit = [c for c in (critical or []) if _w(c)]
    first = [c for c in crit if c in its]
    rest = [i for i in its if i not in first]
    return {"ok": True, "first": first, "then": rest,
            "verdict": f"نسترجع {len(first)} عنصر حرج الأول"}


def hundredfold_test(current, factor: float = 100.0) -> dict:
    """٤٥٠: اختبار المئة ضعف — هل النظام يستحمل ١٠٠ ضعف الحمل؟"""
    try:
        c = _num(current, "الحمل الحالي", 1)
        f = _num(factor, "المضاعف", 2)
    except ValueError as e:
        return {"ok": False, "verdict": str(e)}
    target = round(c * f, 2)
    return {"ok": True, "current": c, "factor": f, "target": target,
            "needs_sharding": target > 1000,
            "verdict": f"الهدف {target} — " + ("محتاج تقسيم" if target > 1000 else "ممكن بنفس البنية")}
