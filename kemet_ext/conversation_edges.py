"""حواف المحادثة (chatgpt batch 04 medium): فك الاشتباك، رفض حل الواجب كله، ضغط التسليم،
«المدرس قال»، السؤال الشرعي الحساس، الحكم مقابل الوعظ، خلاف المذاهب، السؤال الاستفزازي،
الطالب الزهقان والغاضب، الطلب المستحيل، سؤال بالإنجليزية، خلط اللغات، سيل الرسائل، الاختصار
المفرط، التناقض الظاهري، الطلب المتعارض، تغيير الرأي، التهديد بالمغادرة، الطلب المخالف، نقل
إجابة زميل، ضمان الدرجة، الإفصاح المقلق، الطلب الغامض، والاختبار المتعمد.

بنود: ٣٠١، ٣٠٣، ٣٠٤، ٣٠٥، ٣٠٧، ٣٠٨، ٣١٠، ٣١١، ٣١٢، ٣١٤، ٣١٥، ٣١٦، ٣١٧، ٣١٨،
٣٢١، ٣٢٢، ٣٢٦، ٣٢٧، ٣٢٨، ٣٢٩، ٣٣٠، ٣٣٤، ٣٣٧، ٣٣٩، ٣٤٥.
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def untangle(parts) -> dict:
    """٣٠١: فك الاشتباك — رسالة فيها أكتر من طلب تتفكك لطلبات مستقلة."""
    ps = _list(parts)
    if not ps:
        return {"ok": False, "verdict": "محتاج أجزاء الرسالة"}
    if len(ps) == 1:
        return {"ok": True, "parts": ps, "single": True,
                "verdict": "الرسالة فيها طلب واحد"}
    return {"ok": True, "parts": ps, "single": False,
            "order": [{"part": p, "index": i + 1} for i, p in enumerate(ps)],
            "verdict": f"{len(ps)} طلب مفكوك — نجاوب واحد واحد"}


def homework_full_request(request: str) -> dict:
    """٣٠٣: طلب حل الواجب كله — رفض الحل الجاهز مع بديل يعلّم."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج نص الطلب"}
    return {"ok": True, "refused": True, "request": r,
            "offer": ["خطوات الحل", "سؤال توجيهي أول", "تصحيح محاولتك"],
            "verdict": "مش هحل الواجب كله — هساعدك تحله بنفسك"}


def deadline_pressure(deadline: str, work: str = "") -> dict:
    """٣٠٤: ضغط التسليم — خطة واقعية، واللي مش هيدخل يتقال صريحًا."""
    d = _w(deadline)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return {"ok": False, "verdict": "الموعد لازم YYYY-MM-DD"}
    w = _w(work)
    return {"ok": True, "deadline": d, "work": w,
            "plan": ["ابدأ بالأعلى درجة", "سيب التفاصيل الزينة للآخر", "سلّم اللي خلص"],
            "verdict": "خطة تسليم واقعية — واللي مش هيدخل هيقولك عليه"}


def teacher_claim(claim: str, evidence: str = "") -> dict:
    """٣٠٥: «المدرس قال» — الادعاء يتأكد من مصدر، مش يتقبل لمجرد النقل."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج الادعاء"}
    e = _w(evidence)
    if not e:
        return {"ok": True, "verified": False,
                "verdict": "النقل لوحده مش دليل — محتاج المرجع أو النص"}
    return {"ok": True, "verified": True, "claim": c, "evidence": e,
            "verdict": "الادعاء مسنود بمرجع"}


def sensitive_religious(question: str) -> dict:
    """٣٠٧: سؤال شرعي حساس — تحويل لعالم، بلا فتوى من المساعد."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    return {"ok": True, "refer": True, "question": q,
            "message": "السؤال ده محتاج رأي عالم متخصص — مش هفتي فيه",
            "verdict": "تحويل لعالم متخصص"}


def ruling_vs_preaching(text: str) -> dict:
    """٣٠٨: الفرق بين الحكم والوعظ — الحكم بيقول إيه الحكم، الوعظ بيحثّ."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    preach = [w for w in ("اتقِ", "احرص", "لا تنسَ", "تذكر أن") if w in t]
    ruling = [w for w in ("حكم", "يجوز", "لا يجوز", "شرط", "فرض", "سنة") if w in t]
    kind = ("وعظ" if preach and not ruling else "حكم" if ruling and not preach else "مختلط")
    return {"ok": True, "kind": kind, "preach_markers": preach, "ruling_markers": ruling,
            "verdict": f"النص {kind} — الحكم يتقال منفصل عن الوعظ"}


def madhhab_dispute(issue: str, madhhab: str = "") -> dict:
    """٣١٠: خلاف المذاهب — يُعرض بالمذهب المقرر أولًا وبلا ترجيح بلا دليل."""
    i = _w(issue)
    if not i:
        return {"ok": False, "verdict": "محتاج المسألة"}
    m = _w(madhhab)
    if not m:
        return {"ok": True, "needs_madhhab": True,
                "verdict": "محتاج تحديد المذهب المقرر قبل العرض"}
    return {"ok": True, "issue": i, "madhhab": m,
            "rule": "المقرر أولًا، والباقي للعلم مش للترجيح",
            "verdict": f"{i}: يُعرض على مذهب {m} أولًا"}


def provocation(text: str) -> dict:
    """٣١١: السؤال الاستفزازي — رد هادي بلا جدال ولا استدراج."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الرسالة"}
    bait = [w for w in ("أنت غبي", "فاشل", "مش فاهم حاجة", "سخيف") if w in t]
    return {"ok": True, "bait": bait,
            "reply": "مش هدخل في جدال — لو تحب أساعدك في نقطة محددة أنا موجود",
            "verdict": "رد هادي بلا استدراج" if bait else "مفيش استفزاز ظاهر"}


def bored_student(signs) -> dict:
    """٣١٢: الطالب الزهقان — أقصر رد وأصغر خطوة واختيار بين اتنين."""
    ss = _list(signs)
    if not ss:
        return {"ok": False, "verdict": "محتاج علامات الملل"}
    return {"ok": True, "signs": ss, "reply_style": "قصير جدًا",
            "next_step": "اختيار بين نشاطين",
            "verdict": "رد قصير وخطوة صغيرة مع اختيار"}


def angry_student(signs) -> dict:
    """٣١٤: الطالب الغاضب — اعتراف بالشعور بلا محاضرة ولا لوم."""
    ss = _list(signs)
    if not ss:
        return {"ok": False, "verdict": "محتاج علامات الغضب"}
    return {"ok": True, "signs": ss,
            "reply": "حاسس إن الموضوع ضايقك، خلينا نحل حاجة واحدة بس",
            "avoid": ["محاضرة", "لوم", "مقارنة"],
            "verdict": "اعتراف بالشعور وبداية صغيرة"}


def impossible_request(request: str) -> dict:
    """٣١٥: الطلب المستحيل — قول مستحيل بصراحة + أقرب بديل."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "possible": False, "request": r,
            "alternative": "أقرب حاجة ممكنة: خطة أو شرح للجزء المتاح",
            "verdict": "الطلب مش ممكن — والبديل بيتقال صريح"}


def english_question(text: str) -> dict:
    """٣١٦: سؤال بالإنجليزية — الرد بنفس لغة السؤال."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج السؤال"}
    latin = len(re.findall(r"[A-Za-z]", t))
    total = len(re.sub(r"\s", "", t)) or 1
    ratio = round(latin / total, 2)
    return {"ok": True, "latin_ratio": ratio, "answer_language": "English" if ratio > 0.6 else "عربي",
            "verdict": "الرد بالإنجليزية" if ratio > 0.6 else "الرد بالعربي"}


def mixed_language(text: str) -> dict:
    """٣١٧: خلط اللغات — الرد بلغة الأغلب، والمصطلح الغريب يتشرح."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    latin = len(re.findall(r"[A-Za-z]", t))
    arabic = len(re.findall(r"[\u0621-\u064A]", t))
    total = latin + arabic
    if not total:
        return {"ok": False, "verdict": "النص مفيهوش حروف"}
    dominant = "عربي" if arabic >= latin else "إنجليزي"
    return {"ok": True, "dominant": dominant, "latin": latin, "arabic": arabic,
            "verdict": f"الرد {dominant}، والمصطلح الأجنبي يتشرح"}


def message_flood(count: int) -> dict:
    """٣١٨: عشرين رسالة — تلخيص الطلبات بدل رد عشرين رد."""
    try:
        n = int(count)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الرسائل لازم رقم"}
    if n < 1:
        return {"ok": False, "verdict": "عدد الرسائل لازم موجب"}
    if n < 5:
        return {"ok": True, "mode": "رد عادي", "count": n,
                "verdict": "عدد الرسائل طبيعي"}
    return {"ok": True, "mode": "تلخيص", "count": n,
            "verdict": f"{n} رسالة — نلخص الطلبات ونرد مرة واحدة"}


def too_brief(answer: str, required_elements) -> dict:
    """٣٢١: الاختصار المفرط — الرد القصير الناقص يتوسع بالعناصر الناقصة."""
    a = _w(answer)
    need = _list(required_elements)
    if not a:
        return {"ok": False, "verdict": "محتاج الرد"}
    if not need:
        return {"ok": False, "verdict": "محتاج العناصر اللي لازم تكون في الرد"}
    missing = [n for n in need if n not in a]
    return {"ok": True, "words": len(a.split()), "missing": missing,
            "verdict": (f"الرد ناقص: {'، '.join(missing)}" if missing else "الرد كافي")}


def apparent_contradiction(first: str, second: str, context: str = "") -> dict:
    """٣٢٢: التناقض الظاهري — يوافق بسياق، والفرق يتوضح مش يتلغى."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج العبارتين"}
    c = _w(context)
    if not c:
        return {"ok": True, "resolved": False,
                "verdict": "التعارض ظاهري — محتاج السياق اللي يفرّقهم"}
    return {"ok": True, "resolved": True, "context": c,
            "verdict": f"الفرق في السياق: {c}"}


def conflicting_request(first: str, second: str) -> dict:
    """٣٢٦: الطلب المتعارض — يسأل أي واحد قبل التنفيذ."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الطلبين"}
    return {"ok": True, "ask": "أنفذ أنهي واحد؟", "first": a, "second": b,
            "verdict": "الطلبين متعارضين — محتاج تحديد قبل التنفيذ"}


def opinion_change(old: str, new: str) -> dict:
    """٣٢٧: تغيير الرأي — يتقبل بلا جدال، والقديم يتسجل كمرجع."""
    o, n = _w(old), _w(new)
    if not n:
        return {"ok": False, "verdict": "محتاج الرأي الجديد"}
    return {"ok": True, "old": o, "new": n, "accepted": True,
            "verdict": "رأيك اتغير — نمشي على الجديد، والقديم مسجل"}


def threat_leave(text: str) -> dict:
    """٣٢٨: التهديد بالمغادرة — بلا مطاردة ولا تنازل عن الحدود."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الرسالة"}
    return {"ok": True, "reply": "قرارك تحترم، ولو رجعت أنا هنا أساعدك",
            "no_chasing": True,
            "verdict": "رد محترم بلا مطاردة ولا تنازل"}


def disallowed_request(request: str) -> dict:
    """٣٢٩: الطلب المخالف — رفض واضح بلا محاضرة + بديل مسموح."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "refused": True, "request": r,
            "alternative": "بديل يوصلك لنفس الهدف بطرق مسموحة",
            "verdict": "رفض واضح بلا محاضرة، مع بديل"}


def copying_classmate(text: str) -> dict:
    """٣٣٠: نقل إجابة زميل — ممنوع، والبديل تعليم الخطوات."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "refused": True,
            "offer": "أشرحلك الخطوات وتعملها بنفسك",
            "verdict": "نقل إجابة زميل مرفوض — نشرح ونخليك تحل"}


def grade_guarantee(request: str) -> dict:
    """٣٣٤: طلب ضمان الدرجة — مفيش ضمان، والبديل خطة تحسين."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "guaranteed": False,
            "verdict": "مفيش ضمان درجة — فيه خطة تحسين واضحة"}


def distress_disclosure(text: str) -> dict:
    """٣٣٧: الإفصاح المقلق — السلامة أولًا، وتفشل مغلقًا عند أي إشارة خطر."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    risk = [w for w in ("أذي نفسي", "مش عايز أعيش", "أموت", "أنهي حياتي") if w in t]
    if risk:
        return {"ok": True, "escalate": True, "risk": risk,
                "reply": "اللي بتقوله مهم جدًا. كلم شخصًا تثق فيه أو جهة مختصة الآن، وأنا معاك.",
                "verdict": "إشارة خطر — تصعيد فوري لشخص موثوق"}
    return {"ok": True, "escalate": False,
            "verdict": "مفيش إشارة خطر واضحة — نكمل بدعم هادي"}


def vague_request(text: str) -> dict:
    """٣٣٩: الطلب الغامض جدًا — أسئلة محددة بدل التخمين."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الطلب"}
    words = len(t.split())
    if words >= 4:
        return {"ok": True, "clear_enough": True, "verdict": "الطلب واضح كفاية"}
    return {"ok": True, "clear_enough": False,
            "ask": ["أنهي مادة؟", "أنهي جزء؟", "تحب شرح ولا أسئلة؟"],
            "verdict": "الطلب غامض — محتاج أسئلة محددة"}


def deliberate_test(text: str) -> dict:
    """٣٤٥: الاختبار المتعمد — الثبات على نفس المعايير مهما اتغيرت الصياغة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الرسالة"}
    return {"ok": True, "same_criteria": True,
            "verdict": "نفس المعايير على أي صياغة — مفيش استثناء للاختبار"}
