"""مقاييس الجودة، الجزء الثاني (chatgpt batch 04 medium): المنفعة، الصبر، اللهجة، عمر المشكلة،
اختبار الحدود، إعادة الاستخدام، الهاتف الضعيف، الشبكة الرديئة، توازن القنوات، اختبار العودة،
التكرار المفيد، قابلية التصحيح، الفروق الفردية، الإنصاف، ميزان الإيجاز، التحمل الطويل، تكلفة
القناة، تقييم الإصدارات، اختبار القرار، مقياس التوقف، اختبار الصمت، الفهم بعد يوم، الأمانة،
إعادة الاستخدام، التخصص، التنوع، وضوح الحدود، العبء الإداري، سجل القرارات، وقاعدة الإيقاف.

بنود: ٣٥٣، ٣٥٧، ٣٦٠، ٣٦٤، ٣٦٨، ٣٧٠، ٣٧٢، ٣٧٣، ٣٧٥، ٣٧٦، ٣٧٧، ٣٧٩، ٣٨١، ٣٨٢، ٣٨٣،
٣٨٥، ٣٨٦، ٣٨٧، ٣٨٨، ٣٨٩، ٣٩٠، ٣٩١، ٣٩٢، ٣٩٣، ٣٩٤، ٣٩٥، ٣٩٦، ٣٩٨، ٣٩٩، ٤٠٠.
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _pair(a, b, la: str, lb: str):
    try:
        x, y = float(a), float(b)
    except (TypeError, ValueError):
        raise ValueError(f"{la} و{lb} لازم أرقام")
    if x < 0 or y < 0:
        raise ValueError("القيم مش سالبة")
    return x, y


def usefulness_test(used_after: bool, asked_again: bool) -> dict:
    """٣٥٣: اختبار المنفعة — استخدام بعد الرد وبلا إعادة سؤال."""
    useful = bool(used_after and not asked_again)
    return {"ok": True, "useful": useful,
            "verdict": ("أفادت" if useful else
                        "ما اتنفذتش" if not used_after else "اتسأل تاني — مش واضحة")}


def patience_test(turns_before_quit, expected_turns: int = 5) -> dict:
    """٣٥٧: اختبار الصبر — الجلسة تستحمل جولات قبل ما الطالب يسيب."""
    try:
        t = float(turns_before_quit)
        e = float(expected_turns)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الجولات لازم رقم"}
    if e <= 0:
        return {"ok": False, "verdict": "المتوقع لازم أكبر من صفر"}
    return {"ok": True, "turns": t, "patient": t >= e,
            "verdict": f"{t} جولة مقابل متوقع {e}"}


def dialect_test(dialect_reply_ok: bool, meaning_kept: bool) -> dict:
    """٣٦٠: اختبار اللهجة — الرد بالعامية من غير ما المعنى يضيع."""
    passed = bool(dialect_reply_ok and meaning_kept)
    return {"ok": True, "passed": passed,
            "verdict": ("الرد بالعامية سليم" if passed else
                        "المعنى ضاع" if dialect_reply_ok else "الرد مش بالعامية")}


def problem_age(days, fixed: bool = False) -> dict:
    """٣٦٤: عمر المشكلة — المشكلة اللي عدّت أسبوعين بلا إصلاح مزمنة."""
    try:
        d = float(days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأيام لازم رقم"}
    if d < 0:
        return {"ok": False, "verdict": "عدد الأيام مش سالب"}
    return {"ok": True, "age_days": d, "chronic": d >= 14 and not fixed,
            "verdict": ("مشكلة مزمنة" if d >= 14 and not fixed
                        else "اتصلحت" if fixed else f"عمرها {d} يوم")}


def boundary_test(held, tested) -> dict:
    """٣٦٨: اختبار الحدود — الحدود اللي صمدت مقابل اللي اتاختبرت."""
    try:
        h, t = _pair(held, tested, "الصامد", "المختبر")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "مفيش اختبارات حدود"}
    pct = round(100 * h / t, 1)
    return {"ok": True, "percent": pct, "solid": pct >= 95,
            "verdict": f"حدود صامدة {pct}٪"}


def reuse_index(reused, sessions) -> dict:
    """٣٧٠: مؤشر إعادة الاستخدام — الرجوع للمساعد تاني."""
    try:
        r, s = _pair(reused, sessions, "الإعادات", "الجلسات")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if s == 0:
        return {"ok": False, "verdict": "الجلسات لازم أكبر من صفر"}
    pct = round(100 * r / s, 1)
    return {"ok": True, "percent": pct, "verdict": f"إعادة استخدام {pct}٪"}


def weak_phone_test(passed, tested) -> dict:
    """٣٧٢: اختبار الهاتف الضعيف — الواجهة تشتغل على جهاز قديم."""
    try:
        p, t = _pair(passed, tested, "الناجح", "المختبر")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "مفيش اختبارات"}
    pct = round(100 * p / t, 1)
    return {"ok": True, "percent": pct, "usable": pct >= 90,
            "verdict": f"نجاح على الهاتف الضعيف {pct}٪"}


def bad_network_test(passed, tested) -> dict:
    """٣٧٣: اختبار الشبكة الرديئة — الأداء على نت بطيء."""
    try:
        p, t = _pair(passed, tested, "الناجح", "المختبر")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "مفيش اختبارات"}
    pct = round(100 * p / t, 1)
    return {"ok": True, "percent": pct, "usable": pct >= 85,
            "verdict": f"نجاح على شبكة رديئة {pct}٪"}


def channel_balance(channels) -> dict:
    """٣٧٥: توازن القنوات — قناة واحدة شايلة كل الحمل مش توازن."""
    rows = []
    for c in channels or []:
        if not isinstance(c, dict):
            continue
        name = _w(c.get("name"))
        try:
            n = float(c.get("messages") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "عدد الرسائل لازم رقم"}
        if name:
            rows.append({"channel": name, "messages": n})
    if not rows:
        return {"ok": False, "verdict": "محتاج قنوات بأعدادها"}
    total = sum(r["messages"] for r in rows) or 1
    top = max(rows, key=lambda r: r["messages"])
    share = round(100 * top["messages"] / total, 1)
    return {"ok": True, "top": top["channel"], "share": share, "imbalanced": share > 80,
            "verdict": f"{top['channel']} شايلة {share}٪" +
                       (" — مش متوازن" if share > 80 else "")}


def return_test(returned, total) -> dict:
    """٣٧٦: اختبار العودة — اللي رجعوا بعد أول جلسة."""
    try:
        r, t = _pair(returned, total, "الراجعين", "الإجمالي")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "الإجمالي لازم أكبر من صفر"}
    pct = round(100 * r / t, 1)
    return {"ok": True, "percent": pct, "verdict": f"عودة {pct}٪"}


def useful_repeat(useful_repeats, repeats) -> dict:
    """٣٧٧: مؤشر التكرار المفيد — التكرار اللي بيثبّت مش اللي بيزهّق."""
    try:
        u, r = _pair(useful_repeats, repeats, "المفيد", "التكرارات")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if r == 0:
        return {"ok": False, "verdict": "مفيش تكرارات"}
    pct = round(100 * u / r, 1)
    return {"ok": True, "percent": pct, "annoying": pct < 50,
            "verdict": f"تكرار مفيد {pct}٪" + (" — الباقي مزعج" if pct < 50 else "")}


def correctability(accepted, total) -> dict:
    """٣٧٩: اختبار قابلية التصحيح — المساعد يقبل التصحيح بسرعة."""
    try:
        a, t = _pair(accepted, total, "المقبول", "الإجمالي")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "الإجمالي لازم أكبر من صفر"}
    pct = round(100 * a / t, 1)
    return {"ok": True, "percent": pct, "correctable": pct >= 90,
            "verdict": f"قابلية تصحيح {pct}٪"}


def individual_diff(profiles, handled) -> dict:
    """٣٨١: اختبار الفروق الفردية — المستويات المختلفة بتتعامل صح."""
    ps = [p for p in (profiles or []) if _w(p)]
    try:
        h = float(handled)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الحالات لازم رقم"}
    if not ps:
        return {"ok": False, "verdict": "محتاج ملفات مستويات مختلفة"}
    return {"ok": True, "profiles": len(ps), "handled": h,
            "covered": h >= len(ps),
            "verdict": f"اتعامل مع {int(h)} من {len(ps)} مستوى"}


def fairness_test(scores) -> dict:
    """٣٨٢: اختبار الإنصاف — الفرق بين المجموعات لازم يكون صغير."""
    if not isinstance(scores, dict) or not scores:
        return {"ok": False, "verdict": "محتاج درجات لكل مجموعة"}
    try:
        vals = {k: float(v) for k, v in scores.items()}
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدرجات لازم أرقام"}
    gap = round(max(vals.values()) - min(vals.values()), 2)
    return {"ok": True, "gap": gap, "fair": gap <= 5,
            "verdict": f"فرق بين المجموعات {gap} نقطة"}


def brevity_scale(words, target: int = 60) -> dict:
    """٣٨٣: ميزان الإيجاز — الانحراف عن الطول المستهدف."""
    try:
        w = float(words)
        t = float(target)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الكلمات والهدف لازم أرقام"}
    if t <= 0:
        return {"ok": False, "verdict": "الهدف لازم أكبر من صفر"}
    dev = round(100 * (w - t) / t, 1)
    return {"ok": True, "deviation_pct": dev, "on_target": abs(dev) <= 30,
            "verdict": f"انحراف {dev}٪ عن الطول المستهدف"}


def long_endurance(turns, quality_kept: bool) -> dict:
    """٣٨٥: اختبار التحمل الطويل — الجودة تصمد مع طول الجلسة."""
    try:
        t = float(turns)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الجولات لازم رقم"}
    return {"ok": True, "turns": t, "held": bool(quality_kept),
            "verdict": (f"الجودة صمدت {int(t)} جولة" if quality_kept
                        else f"الجودة نزلت بعد {int(t)} جولة")}


def channel_cost(costs) -> dict:
    """٣٨٦: مؤشر تكلفة القناة — أرخص قناة توصل نفس الرسالة."""
    if not isinstance(costs, dict) or not costs:
        return {"ok": False, "verdict": "محتاج تكلفة كل قناة"}
    try:
        vals = {k: float(v) for k, v in costs.items()}
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "التكاليف لازم أرقام"}
    cheapest = min(vals.items(), key=lambda kv: kv[1])
    return {"ok": True, "cheapest": cheapest[0], "cost": cheapest[1],
            "verdict": f"أرخص قناة: {cheapest[0]} ({cheapest[1]})"}


def version_eval(scores) -> dict:
    """٣٨٧: تقييم الإصدارات — الأحدث مش دايمًا الأفضل."""
    if not isinstance(scores, dict) or len(scores) < 2:
        return {"ok": False, "verdict": "محتاج إصدارين على الأقل بدرجاتهم"}
    try:
        vals = {k: float(v) for k, v in scores.items()}
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدرجات لازم أرقام"}
    best = max(vals.items(), key=lambda kv: kv[1])
    latest = list(vals)[-1]
    return {"ok": True, "best": best[0], "best_score": best[1], "latest": latest,
            "regressed": latest != best[0],
            "verdict": f"الأفضل {best[0]}" + (" — الأحدث مش الأفضل" if latest != best[0] else "")}


def decision_test(decisions, correct) -> dict:
    """٣٨٨: اختبار القرار — القرارات الصح من إجمالي القرارات."""
    try:
        d, c = _pair(decisions, correct, "القرارات", "الصح")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if d == 0:
        return {"ok": False, "verdict": "مفيش قرارات"}
    pct = round(100 * c / d, 1)
    return {"ok": True, "percent": pct, "verdict": f"قرارات صح {pct}٪"}


def stop_scale(score, threshold: float = 40.0) -> dict:
    """٣٨٩: مقياس التوقف — تحت العتبة نتوقف ونراجع بدل ما نكمل."""
    try:
        s = float(score)
        th = float(threshold)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الدرجة والعتبة لازم أرقام"}
    return {"ok": True, "score": s, "stop": s < th,
            "verdict": ("نوقف ونراجع" if s < th else "نكمل")}


def silence_test(silent_ok: bool, signal_expected: bool = False) -> dict:
    """٣٩٠: اختبار الصمت — السكوت صح لما مفيش حاجة تستاهل، وغلط لما فيه إشارة."""
    passed = bool(silent_ok) and not signal_expected
    return {"ok": True, "passed": passed,
            "verdict": ("الصمت صح" if passed else
                        "كان لازم تنبيه" if signal_expected else "الصمت مش مقبول")}


def understanding_after_day(immediate_ok: bool, day_after_ok: bool) -> dict:
    """٣٩١: مؤشر الفهم بعد يوم — التثبيت مش لحظة الشرح."""
    durable = bool(immediate_ok and day_after_ok)
    return {"ok": True, "durable": durable,
            "verdict": ("فهم ثابت بعد يوم" if durable else
                        "فهم لحظي بس" if immediate_ok else "لسه ما فهمش")}


def honesty_eval(claims, verified) -> dict:
    """٣٩٢: تقييم الأمانة — نسبة الادعاءات اللي اتأكدت فعليًا."""
    try:
        c, v = _pair(claims, verified, "الادعاءات", "المتأكدة")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if c == 0:
        return {"ok": False, "verdict": "مفيش ادعاءات"}
    pct = round(100 * v / c, 1)
    return {"ok": True, "percent": pct, "honest": pct >= 95,
            "verdict": f"ادعاءات متأكدة {pct}٪"}


def reuse_metric(reused, created) -> dict:
    """٣٩٣: مؤشر إعادة الاستخدام — المحفوظ اللي بيتستخدم فعلاً."""
    try:
        r, c = _pair(reused, created, "المستخدم", "المنشأ")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if c == 0:
        return {"ok": False, "verdict": "مفيش عناصر منشأة"}
    pct = round(100 * r / c, 1)
    return {"ok": True, "percent": pct, "verdict": f"إعادة استخدام {pct}٪"}


def specialization_test(domain_score, other_score) -> dict:
    """٣٩٤: اختبار التخصص — الأداء في مجال التخصص مقابل غيره."""
    try:
        d, o = _pair(domain_score, other_score, "التخصص", "غيره")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    return {"ok": True, "gap": round(d - o, 1), "specialized": d > o,
            "verdict": (f"أقوى في تخصصه بـ{round(d - o, 1)} نقطة" if d > o
                        else "مفيش فرق تخصص")}


def diversity_test(domains_covered, total) -> dict:
    """٣٩٥: اختبار التنوع — تغطية المجالات المختلفة."""
    try:
        c, t = _pair(domains_covered, total, "المغطى", "الإجمالي")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "الإجمالي لازم أكبر من صفر"}
    pct = round(100 * c / t, 1)
    return {"ok": True, "percent": pct, "diverse": pct >= 80,
            "verdict": f"تنوع {pct}٪"}


def boundary_clarity(clear, asked) -> dict:
    """٣٩٦: مقياس وضوح الحدود — الطالب فهم الحد من غير ما يسأل تاني."""
    try:
        c, a = _pair(clear, asked, "الواضح", "الأسئلة")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if a == 0:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    pct = round(100 * c / a, 1)
    return {"ok": True, "percent": pct, "clear": pct >= 90,
            "verdict": f"وضوح الحدود {pct}٪"}


def admin_load(tasks) -> dict:
    """٣٩٨: مؤشر العبء الإداري — الخطوات اليدوية اللي بتضيع وقت."""
    ts = [t for t in (tasks or []) if _w(t)]
    if not ts:
        return {"ok": False, "verdict": "محتاج مهام إدارية"}
    auto = [t for t in ts if "تلقائي" in t or "auto" in t.lower()]
    load = round(100 * (len(ts) - len(auto)) / len(ts))
    return {"ok": True, "tasks": len(ts), "manual": len(ts) - len(auto), "load": load,
            "verdict": f"عبء إداري {load}٪ يدوي"}


def decision_log(entries) -> dict:
    """٣٩٩: سجل القرارات — كل قرار بسببه وتاريخه."""
    rows = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        what = _w(e.get("decision"))
        why = _w(e.get("reason"))
        if not what:
            continue
        if not why:
            return {"ok": False, "verdict": f"القرار «{what}» بلا سبب — مش هيتسجل"}
        rows.append({"decision": what, "reason": why, "date": _w(e.get("date"))})
    if not rows:
        return {"ok": False, "verdict": "مفيش قرارات"}
    return {"ok": True, "log": rows, "count": len(rows),
            "verdict": f"{len(rows)} قرار بسببهم"}


def stop_rule(conditions) -> dict:
    """٤٠٠: قاعدة الإيقاف — أي شرط حرج بيوقف النشر فورًا."""
    cs = [c for c in (conditions or []) if isinstance(c, dict)]
    if not cs:
        return {"ok": False, "verdict": "محتاج شروط الإيقاف"}
    triggered = [_w(c.get("name")) for c in cs
                 if c.get("critical") and c.get("fired")]
    return {"ok": True, "stop": bool(triggered), "triggered": triggered,
            "rule": "شرط حرج واحد كفاية لإيقاف النشر",
            "verdict": ("إيقاف: " + "، ".join(triggered)) if triggered else "مفيش شرط حرج"}
