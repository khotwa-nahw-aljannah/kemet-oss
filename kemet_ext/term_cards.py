"""بطاقات المصطلح وإعادة الصياغة (gemini 13، ١٦ بندًا): بطاقة مصطلح عند أول ظهور،
المصطلح الإنجليزي الأكاديمي، المصطلح المركب بأجزائه، التحقق قبل الإطالة، مصطلح علوم
القرآن، اختلاف إطلاق المصطلح بين بابين، الشرح بالنفي، المصطلح في اختصار أو رمز،
أربع طرق لإعادة صياغة الفكرة، وأخطاء الأسماء الموصولة والخمسة والتاء والربط بالعطف.

القاعدة: المصطلح يتوضّح عند أول ظهور ببطاقة قصيرة، والشرح بالنفي مع التعريف مش بدله.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def term_card(term: str, meaning: str = "", at_first_use: bool = True) -> dict:
    """١٥٩٩: بطاقة مصطلح مختصرة عند أول ظهور."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    m = _w(meaning)
    if not m:
        return {"ok": False, "verdict": f"«{t}» محتاج معنى في بطاقة قصيرة"}
    if not at_first_use:
        return {"ok": True, "card": None,
                "verdict": "المصطلح اتشرح قبل كده — مفيش بطاقة تانية"}
    return {"ok": True, "card": f"{t}: {m}", "verdict": f"بطاقة: {t}: {m}"}


def academic_english_term(term: str, arabic_gloss: str = "") -> dict:
    """١٦٠٢: المصطلح الإنجليزي الأكاديمي الجديد في المنهج."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    g = _w(arabic_gloss)
    if not g:
        return {"ok": False, "verdict": f"«{t}» محتاج مقابل عربي عشان ما يعطّلش الفقرة"}
    return {"ok": True, "term": t, "gloss": g, "verdict": f"{t} = {g}"}


def compound_term(term: str, parts) -> dict:
    """١٦٠٣: المصطلح المركب — تقسيم جزأيه أولًا."""
    t = _w(term)
    ps = [_w(p) for p in (parts or []) if _w(p)]
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    if len(ps) < 2:
        return {"ok": False, "verdict": "المصطلح مركب ومحتاج تقسيم لأجزائه مع معنى كل جزء"}
    return {"ok": True, "term": t, "parts": ps,
            "verdict": f"{t} = {' + '.join(ps)}"}


def check_known_before_explaining(term: str, student_knows: bool) -> dict:
    """١٦٠٤: التحقق إن الطالب يعرف المصطلح قبل إطالة شرحه."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    if student_knows:
        return {"ok": True, "explain": False,
                "verdict": f"الطالب يعرف «{t}» — تأكيد وتطبيق بدل شرح طويل"}
    return {"ok": True, "explain": True, "verdict": f"«{t}» جديد — يتشرح باختصار"}


def quran_science_term(term: str, verse_position: str = "") -> dict:
    """١٦٠٧: مصطلح في التفسير أو علوم القرآن مربوط بموضعه."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    p = _w(verse_position)
    if not p:
        return {"ok": False, "verdict": f"«{t}» محتاج ربطه بموضعه في الآية"}
    return {"ok": True, "term": t, "position": p, "verdict": f"{t} مربوط بموضعه: {p}"}


def term_two_babes(term: str, bab_one: str, bab_two: str) -> dict:
    """١٦١١: المصطلح اللي إطلاقه بيختلف بين بابين."""
    t = _w(term)
    a, b = _w(bab_one), _w(bab_two)
    if not t or not a or not b:
        return {"ok": False, "verdict": "محتاج المصطلح والبابين"}
    same = a == b
    return {"ok": True, "term": t, "bab_one": a, "bab_two": b, "same": same,
            "verdict": (f"«{t}» بنفس المعنى في البابين" if same
                        else f"«{t}» مختلف الإطلاق: في الأول {a} وفي التاني {b} — يتقال صريح")}


def explain_by_negation(term: str, not_meaning: str = "") -> dict:
    """١٦١٥: توضيح المصطلح بنفي ما ليس مقصودًا به."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    n = _w(not_meaning)
    if not n:
        return {"ok": False, "verdict": f"«{t}» محتاج بيان ما لا يُقصد به"}
    return {"ok": True, "term": t, "not": n,
            "rule": "النفي مكمّل للتعريف مش بديل عنه",
            "verdict": f"{t} ≠ {n} (مع التعريف الموجب)"}


def abbreviation_term(symbol: str, expansion: str = "") -> dict:
    """١٦١٦: مصطلح ورد في اختصار أو رمز."""
    s = _w(symbol)
    if not s:
        return {"ok": False, "verdict": "محتاج الرمز"}
    e = _w(expansion)
    if not e:
        return {"ok": False, "verdict": f"«{s}» رمز بلا فك — ما يتشرحش كأنه كلمة"}
    return {"ok": True, "symbol": s, "expansion": e, "verdict": f"{s} = {e}"}


def rephrase_short_and_detailed(idea: str) -> dict:
    """١٦٢٧: صياغة خاطفة وصياغة مفصلة."""
    i = _w(idea)
    if not i:
        return {"ok": False, "verdict": "محتاج الفكرة"}
    words = i.split()
    return {"ok": True, "short": " ".join(words[:8]) + ("…" if len(words) > 8 else ""),
            "detailed": i,
            "verdict": "صياغتين: خاطفة ومفصلة"}


def rephrase_comparison_and_definition(idea: str, known_idea: str = "") -> dict:
    """١٦٢٩: صياغة بالمقارنة وصياغة بالتعريف."""
    i = _w(idea)
    if not i:
        return {"ok": False, "verdict": "محتاج الفكرة"}
    k = _w(known_idea)
    if not k:
        return {"ok": False, "verdict": "المقارنة محتاجة فكرة معروفة نقارن بيها"}
    return {"ok": True, "by_comparison": f"{i} زي {k} في… وبيختلف عنه في…",
            "by_definition": f"{i}: هو…", "verdict": "صياغة بالمقارنة وصياغة بالتعريف"}


def rephrase_q_and_a_and_report(idea: str) -> dict:
    """١٦٣١: صياغة سؤال وجواب وصياغة تقريرية."""
    i = _w(idea)
    if not i:
        return {"ok": False, "verdict": "محتاج الفكرة"}
    return {"ok": True, "qa": f"إيه {i}؟ …", "report": f"{i}: …",
            "verdict": "صياغة سؤال وجواب وصياغة تقريرية"}


def rephrase_applied_and_theoretical(idea: str) -> dict:
    """١٦٣٣: صياغة عملية تطبيقية وصياغة نظرية."""
    i = _w(idea)
    if not i:
        return {"ok": False, "verdict": "محتاج الفكرة"}
    return {"ok": True, "applied": f"فايدة {i} في الواقع: …", "theoretical": f"أصل {i}: …",
            "verdict": "صياغة تطبيقية وصياغة نظرية"}


def relative_nouns_check(text: str) -> dict:
    """١٦٥٢: أخطاء الأسماء الموصولة والأسماء الخمسة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    issues = []
    if re.search(r"(?<![\u0621-\u064a])الذى(?![\u0621-\u064a])", t):
        issues.append("«الذى» بألف مقصورة — الصح «الذي»")
    if re.search(r"(?<![\u0621-\u064a])اللذى(?![\u0621-\u064a])", t):
        issues.append("«اللذى» — الصح «اللذان» أو «الذين» حسب السياق")
    if "أبو" in t and "أبى" in t:
        issues.append("خلط بين «أبو» و«أبى» في الأسماء الخمسة")
    return {"ok": not issues, "issues": issues,
            "verdict": (f"{len(issues)} خطأ في الموصول/الخمسة" if issues else "مفيش أخطاء")}


def two_phrasings_of_definition(definition: str, parts) -> dict:
    """١٦٦٥: صياغتين لنفس التعريف لتسهيل الحفظ."""
    d = _w(definition)
    ps = [_w(p) for p in (parts or []) if _w(p)]
    if not d:
        return {"ok": False, "verdict": "محتاج التعريف"}
    if len(ps) < 2:
        return {"ok": False, "verdict": "التعريف محتاج تقسيمه لعناصره لصياغة تانية"}
    return {"ok": True, "whole": d, "split": " + ".join(ps),
            "verdict": "التعريف بصيغتين: كامل ومقسّم"}


def ta_marbuta_vs_open(text: str) -> dict:
    """١٦٧٢: أخطاء التاء المفتوحة والمربوطة في الأفعال والأسماء."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    issues = []
    for word in re.findall(r"[\u0621-\u064a]{3,}", t):
        if word.endswith("ه") and word[:-1] + "ة" in t:
            issues.append(f"«{word}» يمكن تكون بتاء مربوطة")
        if word.endswith("ت") and word in ("كانتْ",):
            continue
    return {"ok": not issues, "issues": issues,
            "verdict": (f"{len(issues)} كلمة محتاجة مراجعة تاء" if issues
                        else "التاء المفتوحة والمربوطة سليمة")}


def conjunction_choice(events, conjunction: str) -> dict:
    """١٦٧٧: الربط بين الجمل بحروف العطف المناسبة."""
    ev = [_w(e) for e in (events or []) if _w(e)]
    c = _w(conjunction)
    if len(ev) < 2:
        return {"ok": False, "verdict": "محتاج جملتين على الأقل"}
    if c not in ("و", "ف", "ثم", "لكن", "أو"):
        return {"ok": False, "options": ["و", "ف", "ثم", "لكن", "أو"], "verdict": "حرف عطف غير معروف"}
    if c == "و" and len(ev) > 2:
        return {"ok": False, "conjunction": c,
                "verdict": "ربط أحداث متتابعة بـ«و» بيضيّع الترتيب — استخدم «ثم» أو «فـ»"}
    return {"ok": True, "conjunction": c, "events": ev,
            "verdict": f"الربط بـ«{c}» مناسب لعدد {len(ev)} أحداث"}
