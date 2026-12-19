"""توفير الباقة والبطارية: استهلاك كل أمر، تحذير قبل العملية الثقيلة، وضع التوفير،
حذف المقدمات، تفضيل النص على الروابط، تحويل الفقرات لنقاط، ضغط يحافظ على المصطلحات،
الإجابة أولًا ثم التفصيل، عدم تكرار نص السؤال، منع الصور غير المطلوبة، دقة الصورة،
منع العمل في الخلفية، تجميع الإشعارات، تصغير الصور، وضع المذاكرة الموفّر، فحص وضوح
الصورة، تأجيل الإضافات، الروابط الضرورية بس، الوضع الخفيف الطارئ، مطابقة طول الرد
لعمق السؤال، وحفظ تفضيلات التوفير.

بنود دفعة ١٠ جيميناي (high): ١١٥٢–١٢١١.
"""
from __future__ import annotations

import re

GREETING = ("أهلاً", "اهلا", "مرحبًا", "مرحبا", "أهلاً بك", "يسعدني", "بكل سرور",
            "تفضل", "حياك الله")
FOOTER = ("لو محتاج أي حاجة تانية", "لا تتردد", "في أي وقت", "تحياتي", "بالتوفيق")

LIGHT_COMMANDS = ("سؤال", "مراجعة سريعة", "تصحيح")

REPLY_BUDGET = {"بسيط": 3, "متوسط": 6, "مركب": 12}


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _kb(text: str) -> float:
    return round(len(str(text or "").encode("utf-8")) / 1024.0, 2)


def data_usage_per_command(usage) -> dict:
    """متوسط حجم البيانات لكل نوع أمر (البند ١١٥٢)."""
    rows = [u for u in (usage or []) if str(u.get("command") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش قياسات استهلاك"}
    agg = {}
    for u in rows:
        key = str(u["command"]).strip()
        agg.setdefault(key, []).append(float(u.get("kb", 0)))
    table = [{"command": k, "avg_kb": round(sum(v) / len(v), 2), "runs": len(v)}
             for k, v in agg.items()]
    table.sort(key=lambda r: (r["avg_kb"], r["command"]))
    return {"ok": True, "table": table, "lightest": table[0]["command"],
            "verdict": (f"أخف أمر: {table[0]['command']} ({table[0]['avg_kb']:g} ك.ب)، "
                        f"وأثقل: {table[-1]['command']} ({table[-1]['avg_kb']:g} ك.ب)")}


def warn_heavy(estimated_kb: float, threshold_kb: float = 100.0) -> dict:
    """تحذير مسبق قبل أي عملية مرتفعة البيانات (البند ١١٥٣)."""
    if estimated_kb < 0 or threshold_kb <= 0:
        return {"ok": False, "verdict": "أرقام الحجم غير صالحة"}
    if estimated_kb < float(threshold_kb):
        return {"ok": True, "warn": False,
                "verdict": f"{estimated_kb:g} ك.ب أقل من العتبة {float(threshold_kb):g} — مفيش تحذير"}
    return {"ok": True, "warn": True, "size_kb": float(estimated_kb),
            "options": ("كمّل", "قلّل الحجم"),
            "verdict": f"العملية دي {estimated_kb:g} ك.ب — أقولك قبل ما أبدأ: تكمّل ولا نقلّل؟"}


def saver_mode(text: str) -> dict:
    """وضع توفير الباقة: تقليص الرد وحذف الحشو (البند ١١٥٤)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص يتقلّص"}
    lines = [l.strip() for l in body.splitlines() if l.strip()]
    kept = [l for l in lines if not any(_norm(l).startswith(_norm(g)) for g in GREETING + FOOTER)]
    out = "\n".join(kept or lines)
    out = re.sub(r"[ \t]{2,}", " ", out).strip()
    return {"ok": True, "text": out, "saved_kb": round(_kb(body) - _kb(out), 2),
            "verdict": f"اتقلّص الرد: وفّر {round(_kb(body) - _kb(out), 2):g} ك.ب"}


def strip_boilerplate(text: str) -> dict:
    """حذف المقدمات والتذييلات المتكررة (البند ١١٥٥)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    out = body
    removed = []
    for phrase in GREETING + FOOTER:
        if _norm(phrase) and _norm(phrase) in _norm(out):
            removed.append(phrase)
            out = re.sub(re.escape(phrase) + r"[،,:.\s]*", "", out)
    out = re.sub(r"\s{2,}", " ", out).strip()
    return {"ok": True, "text": out, "removed": removed,
            "verdict": (f"اتشال {len(removed)} عبارة زايدة — الرد يبدأ بالمعلومة" if removed
                        else "مفيش مقدمات ولا تذييل")}


def prefer_text_over_links(answer: str, links) -> dict:
    """تفضيل النص المباشر على الروابط والمرفقات الثقيلة (البند ١١٥٧)."""
    body = str(answer or "").strip()
    links = [str(l) for l in (links or [])]
    if not body and not links:
        return {"ok": False, "verdict": "مفيش رد ولا روابط"}
    if not links:
        return {"ok": True, "ok_to_send": True, "links": [],
                "verdict": "رد نصي بس — أخف حاجة"}
    if body:
        return {"ok": True, "ok_to_send": True, "links": links[:1],
                "verdict": f"النص موجود، والرابط الضروري واحد بس ({links[0]})"}
    return {"ok": True, "ok_to_send": False, "links": [],
            "verdict": "رد بروابط من غير نص — يتحوّل لشرح نصي مباشر"}


def to_bullets(text: str) -> dict:
    """تحويل الفقرات الطويلة إلى نقاط مركزة (البند ١١٥٩)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    parts = [p.strip(" .،") for p in re.split(r"[.؟!\n]+", body) if p.strip()]
    bullets = [f"• {p}" for p in parts]
    out = "\n".join(bullets)
    delta = round(_kb(body) - _kb(out), 2)
    return {"ok": True, "text": out, "count": len(bullets), "delta_kb": delta,
            "saves": delta > 0,
            "verdict": (f"{len(bullets)} نقطة — وفّرت {delta:g} ك.ب" if delta > 0 else
                        f"{len(bullets)} نقطة للقراءة الأسرع، ومفيش توفير في الحجم هنا")}


def compress_keep_terms(text: str, terms) -> dict:
    """ضغط النص مع الإبقاء الصارم على المصطلحات (البند ١١٦٣)."""
    body = str(text or "").strip()
    terms = [str(t) for t in (terms or []) if str(t).strip()]
    if not body:
        return {"ok": False, "verdict": "مفيش نص يتضغط"}
    if not terms:
        return {"ok": False, "verdict": "مفيش مصطلحات محددة — الضغط من غيرها بيضيّع المعنى"}
    out = body
    for phrase in ("في الواقع", "بشكل عام", "من الجدير بالذكر", "كما تعلم", "باختصار شديد"):
        out = out.replace(phrase, "")
    out = re.sub(r"\s{2,}", " ", out).strip()
    lost = [t for t in terms if _norm(t) not in _norm(out)]
    return {"ok": not lost, "text": out, "lost_terms": lost,
            "saved_kb": round(_kb(body) - _kb(out), 2),
            "verdict": ("اتضغط والمصطلحات كلها موجودة" if not lost
                        else "الضغط شال مصطلح: " + "، ".join(lost) + " — مرفوض")}


def answer_then_detail(short: str, detail: str) -> dict:
    """الإجابة النهائية أولًا ثم التفصيل عند الطلب (البند ١١٦٤)."""
    if not str(short or "").strip():
        return {"ok": False, "verdict": "مفيش إجابة مباشرة"}
    return {"ok": True, "first": str(short).strip(),
            "on_request": str(detail or "").strip(),
            "prompt": "تحب التفصيل؟ اكتب: فصّل",
            "verdict": f"الرد الأول {_kb(short):g} ك.ب بس — التفصيل مستني طلب"}


def avoid_repeating_question(question: str, reply: str) -> dict:
    """عدم إعادة نص السؤال كاملًا في التصحيح (البند ١١٦٨)."""
    q = str(question or "").strip()
    r = str(reply or "").strip()
    if not q or not r:
        return {"ok": False, "verdict": "محتاج السؤال والرد"}
    if _norm(q) and _norm(q) in _norm(r):
        head = " ".join(q.split()[:3])
        trimmed = r.replace(q, f"سؤال «{head}…»")
        return {"ok": True, "text": trimmed, "repeated": True,
                "saved_kb": round(_kb(r) - _kb(trimmed), 2),
                "verdict": f"نص السؤال مكرر — اتشال واستُبدل بـ«{head}…»"}
    return {"ok": True, "text": r, "repeated": False, "verdict": "مفيش تكرار لنص السؤال"}


def needs_image(kind: str, requested: bool = False, necessary: bool = False) -> dict:
    """منع إرسال صور غير مطلوبة (البند ١١٧٤)."""
    if requested or necessary:
        return {"ok": True, "send": True, "verdict": "الصورة مطلوبة أو لازمة — تتبعت"}
    return {"ok": True, "send": False,
            "verdict": f"«{kind or 'رد نصي'}» مش محتاج صورة — الشرح النصي كافي وبيوفر باقة"}


def image_quality_advice(current_kb: float, target_kb: float = 300.0) -> dict:
    """إرشاد دقة كافية عند تصوير صفحة للبوت (البند ١١٧٨)."""
    if current_kb <= 0:
        return {"ok": False, "verdict": "حجم الصورة غير صالح"}
    if current_kb <= float(target_kb):
        return {"ok": True, "advice": "الحجم مناسب", "verdict": "الصورة خفيفة وكافية"}
    factor = round(float(target_kb) / current_kb, 2)
    return {"ok": True, "advice": f"صغّرها لحوالي {factor:.0%} من حجمها الحالي",
            "verdict": f"{current_kb:g} ك.ب أكبر من اللازم ({float(target_kb):g}) — صوّر بوضوح كافٍ بس"}


def background_policy() -> dict:
    """منع العمل المستمر في الخلفية (البند ١١٨٢)."""
    return {"ok": True,
            "rules": ("الرد عند الطلب والرسائل بس", "مفيش نبضات أو مهام خلفية مستمرة",
                      "مفيش رسائل متلاحقة غير مطلوبة توقّظ الشاشة"),
            "verdict": "التطبيق ما بيشتغلش في الخلفية — البطارية تفضل مع الطالب"}


def group_notifications(items, max_per_day: int = 1) -> dict:
    """تجميع الإشعارات غير العاجلة في إشعار واحد (البند ١١٨٣)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش إشعارات"}
    urgent = [i for i in rows if i.get("urgent")]
    rest = [i for i in rows if not i.get("urgent")]
    return {"ok": True, "urgent": urgent, "digest": rest, "digest_count": len(rest),
            "max_per_day": int(max_per_day),
            "verdict": (f"{len(urgent)} عاجل يتبعت فورًا، و{len(rest)} في إشعار واحد مجمّع"
                        if rest else "كله عاجل — يتبعت زي ما هو")}


def shrink_image(width: int, height: int, max_dim: int = 1600) -> dict:
    """تصغير الصورة لحجم عملي مع الحفاظ على وضوح النص (البند ١١٨٥)."""
    width, height, max_dim = int(width), int(height), int(max_dim)
    if width <= 0 or height <= 0:
        return {"ok": False, "verdict": "أبعاد الصورة غير صالحة"}
    if max_dim <= 0:
        return {"ok": False, "verdict": "الحد الأقصى للأبعاد غير صالح"}
    longest = max(width, height)
    if longest <= max_dim:
        return {"ok": True, "resize": False, "width": width, "height": height,
                "verdict": "الصورة أصلاً في الحجم العملي"}
    factor = max_dim / longest
    return {"ok": True, "resize": True,
            "width": int(width * factor), "height": int(height * factor),
            "factor": round(factor, 3),
            "verdict": f"تصغير لـ{int(width * factor)}×{int(height * factor)} — النص يفضل واضح"}


def study_power_mode() -> dict:
    """وضع المذاكرة الموفّر للطاقة (البند ١١٨٨)."""
    return {"ok": True,
            "settings": {"ردود": "قصيرة نصية", "إشعارات": "أقل", "صور": "عند الطلب بس",
                         "جلسات": "قصيرة متفرقة مش متواصلة ثقيلة"},
            "verdict": "وضع المذاكرة الموفّر: نص قصير وإشعارات أقل وحرارة أقل"}


def check_image_quality(meta) -> dict:
    """فحص وضوح الصورة قبل معالجة مرهقة (البند ١١٩١)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات للصورة"}
    blur = float(meta.get("blur_score", 0))
    cropped = bool(meta.get("cropped", False))
    readable = bool(meta.get("text_detected", True))
    problems = []
    if blur >= 0.6:
        problems.append("الصورة مشوشة")
    if cropped:
        problems.append("الإطار مقطوع")
    if not readable:
        problems.append("مفيش نص مقروء")
    if problems:
        return {"ok": True, "process": False, "problems": problems,
                "ask": "صوّر الصفحة تاني بإضاءة أحسن وبالإطار كامل",
                "verdict": "مش هعالجها: " + "، ".join(problems)}
    return {"ok": True, "process": True, "problems": [],
            "verdict": "الصورة واضحة — ينفع المعالجة"}


def defer_optional(extras, requested) -> dict:
    """تشغيل التحليلات الإضافية عند الطلب بس (البند ١١٩٦)."""
    rows = [str(e) for e in (extras or []) if str(e).strip()]
    wanted = {_norm(r) for r in (requested or [])}
    now = [e for e in rows if _norm(e) in wanted]
    later = [e for e in rows if _norm(e) not in wanted]
    return {"ok": True, "now": now, "later": later,
            "verdict": (f"اتنفّذ {len(now)} تحليل مطلوب، و{len(later)} مستني طلب صريح"
                        if later else "كل التحليلات المطلوبة اتنفّذت")}


def links_policy(links) -> dict:
    """رابط ضروري واحد بس بدل روابط متعددة (البند ١١٩٩)."""
    rows = [str(l) for l in (links or []) if str(l).strip()]
    if not rows:
        return {"ok": True, "keep": [], "verdict": "مفيش روابط — المعلومة جوه المحادثة"}
    if len(rows) == 1:
        return {"ok": True, "keep": rows, "verdict": "رابط واحد ضروري"}
    return {"ok": True, "keep": rows[:1], "dropped": len(rows) - 1,
            "verdict": f"اتساب رابط واحد بس، و{len(rows) - 1} اتشالوا — الحل جوه المحادثة"}


def low_battery_mode(battery_pct: float, threshold: float = 20.0) -> dict:
    """الوضع الخفيف الطارئ عند انخفاض الشحن (البند ١٢٠٤)."""
    pct = float(battery_pct)
    if not 0 <= pct <= 100:
        return {"ok": False, "verdict": "نسبة الشحن غير صالحة"}
    if pct > float(threshold):
        return {"ok": True, "light_mode": False,
                "verdict": f"الشحن {pct:g}% — الوضع العادي كافي"}
    return {"ok": True, "light_mode": True,
            "settings": {"الأسئلة والحلول الفورية": "شغّالة", "الملخصات والإحصاءات": "مؤجلة",
                         "التنبيهات الثانوية": "مؤجلة"},
            "verdict": f"الشحن {pct:g}% — وضع خفيف: الأسئلة والحلول بس، والباقي بعدين"}


def size_reply(kind: str, requested_points: int = 0) -> dict:
    """مطابقة طول الرد مع طبيعة السؤال (البند ١٢١٠)."""
    key = str(kind or "").strip()
    if key not in REPLY_BUDGET:
        return {"ok": False, "verdict": "نوع السؤال مش معروف: بسيط / متوسط / مركب"}
    budget = int(requested_points) if requested_points > 0 else REPLY_BUDGET[key]
    if key == "بسيط" and budget > 5:
        return {"ok": False, "budget": budget,
                "verdict": "سؤال بسيط برد طويل — إطالة مش مطلوبة"}
    if key == "مركب" and budget < 4:
        return {"ok": False, "budget": budget,
                "verdict": "سؤال مركب برد مختصر زيادة — ده اختصار مخل"}
    return {"ok": True, "budget": budget,
            "verdict": f"{key}: الرد في حدود {budget} نقاط"}


def save_preferences(prefs, existing=None) -> dict:
    """حفظ تفضيلات التوفير والبطارية وتطبيقها بعد كده (البند ١٢١١)."""
    saved = dict(existing or {})
    if not prefs:
        return {"ok": False, "verdict": "مفيش تفضيلات تحفظ"}
    saved.update({str(k): v for k, v in prefs.items()})
    return {"ok": True, "saved": saved,
            "verdict": f"اتحفظت {len(saved)} تفضيل — هتتطبق تلقائيًا في الجلسات الجاية"}


def apply_preferences(prefs) -> dict:
    """تطبيق التفضيلات المحفوظة على الجلسة الحالية (البند ١٢١١)."""
    if not prefs:
        return {"ok": True, "applied": {}, "verdict": "مفيش تفضيلات محفوظة — الوضع الافتراضي"}
    applied = {str(k): v for k, v in prefs.items()}
    return {"ok": True, "applied": applied,
            "verdict": f"اتطبّق {len(applied)} تفضيل محفوظ، وتقدر تعدّله في أي وقت"}
