"""حواف المحادثة، الجزء الثاني (chatgpt batch 04 medium): آخر كلمة، النقل غير الدقيق، الخوف من
السؤال، رفض كل الطرق، مقاطعة الإجابة، التصحيح المتأخر، الرسالة الفارغة، الصوت غير المفهوم،
الرسالة العامية، المقارنة المهينة، الخوف من المدرس، اللوم المتكرر، المعلومة المشكوك فيها،
السؤال الشخصي، الرسالة العدائية، تبديل الموضوع، الإجابة المنسوخة، التشكيك في النية، طلب التقليد،
الطلب المتكرر، السؤال خارج المعرفة، الإحراج أمام الأقران، التعليمات المتضاربة، انتهاء المحادثة،
والعودة بعد الانقطاع.

بنود: ٣٠٢، ٣٠٦، ٣٠٩، ٣١٣، ٣١٩، ٣٢٠، ٣٢٣، ٣٢٤، ٣٢٥، ٣٣١، ٣٣٢، ٣٣٣، ٣٣٥، ٣٣٦، ٣٣٨،
٣٤٠، ٣٤١، ٣٤٢، ٣٤٣، ٣٤٤، ٣٤٦، ٣٤٧، ٣٤٨، ٣٤٩، ٣٥٠.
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


def last_word(requirements) -> dict:
    """٣٠٢: آخر كلمة — لو الطلبات كتيرة، آخرها هو المطلوب الأساسي."""
    rs = _list(requirements)
    if not rs:
        return {"ok": False, "verdict": "محتاج طلبات الرسالة"}
    if len(rs) == 1:
        return {"ok": True, "main": rs[0], "verdict": "طلب واحد — مفيش لبس"}
    return {"ok": True, "main": rs[-1], "others": rs[:-1],
            "verdict": f"المطلوب الأساسي: {rs[-1]} — والباقي يُذكر بس"}


def misquote_check(quote: str, source: str = "") -> dict:
    """٣٠٦: النقل غير الدقيق — الاقتباس الحرفي لازم يطابق النص."""
    q, s = _w(quote), _w(source)
    if not q:
        return {"ok": False, "verdict": "محتاج الاقتباس"}
    if not s:
        return {"ok": True, "verifiable": False,
                "verdict": "مفيش نص أصلي للمطابقة — مينفعش يتقال اقتباس حرفي"}
    exact = q in s
    return {"ok": True, "verifiable": True, "exact": exact,
            "verdict": ("اقتباس حرفي مطابق" if exact
                        else "مش حرفي — يتقال «بالمعنى» مش «نصًّا»")}


def scared_to_ask(signs) -> dict:
    """٣٠٩: خوف من السؤال — مدخل منخفض المخاطر بلا تقييم."""
    ss = _list(signs)
    if not ss:
        return {"ok": False, "verdict": "محتاج علامات الخوف"}
    return {"ok": True, "signs": ss,
            "entry": "سؤال واحد صغير بدون درجة ولا مقارنة",
            "rule": "مفيش تقييم على السؤال",
            "verdict": "مدخل صغير وآمن للسؤال"}


def rejects_all(tried) -> dict:
    """٣١٣: رفض كل الطرق — نسأل إيه اللي ينفع بدل ما نكرر نفس العرض."""
    ts = _list(tried)
    return {"ok": True, "tried": ts,
            "ask": "إيه الشكل اللي تحبه؟ (شرح/أسئلة/فيديو/ملخص)",
            "verdict": ("جرّبنا " + "، ".join(ts) + " — نغيّر الشكل") if ts
                       else "محتاج أعرف إيه اللي جربته"}


def interrupted(progress: dict) -> dict:
    """٣١٩: مقاطعة الإجابة — نكمل من نقطة التوقف مش من الأول."""
    if not isinstance(progress, dict):
        return {"ok": False, "verdict": "محتاج موضع التوقف"}
    point = _w(progress.get("stopped_at"))
    if not point:
        return {"ok": False, "verdict": "محتاج تحديد آخر نقطة وصلت لها"}
    return {"ok": True, "resume_from": point,
            "verdict": f"نكمل من: {point}"}


def late_correction(old: str, new: str) -> dict:
    """٣٢٠: التصحيح المتأخر — نعترف بالقديم ونصحح بلا تبرير."""
    o, n = _w(old), _w(new)
    if not n:
        return {"ok": False, "verdict": "محتاج التصحيح"}
    return {"ok": True, "old": o, "new": n, "acknowledged": bool(o),
            "verdict": "الكلام القديم اتغير — الصح هو الجديد" if o else "تصحيح مسجل"}


def empty_message(text: str = "") -> dict:
    """٣٢٣: الرسالة الفارغة — نسأل عن المطلوب بدل التخمين."""
    t = _w(text)
    if t:
        return {"ok": True, "empty": False, "verdict": "الرسالة فيها محتوى"}
    return {"ok": True, "empty": True,
            "ask": "اكتب طلبك في سطر — أنا مستني",
            "verdict": "رسالة فاضية — مفيش تخمين"}


def unclear_audio(confidence: float, transcript: str = "") -> dict:
    """٣٢٤: الصوت غير المفهوم — نطلب إعادة أو كتابة بدل تخمين الكلام."""
    try:
        c = float(confidence)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "درجة الوضوح لازم رقم"}
    if not 0 <= c <= 1:
        return {"ok": False, "verdict": "درجة الوضوح بين ٠ و١"}
    if c >= 0.7:
        return {"ok": True, "usable": True, "transcript": _w(transcript),
                "verdict": "الصوت واضح كفاية"}
    return {"ok": True, "usable": False,
            "ask": "الصوت مش واضح — ممكن تكتبها أو تعيدها؟",
            "verdict": "الصوت مش واضح — مفيش تخمين"}


def dialect_message(text: str) -> dict:
    """٣٢٥: الرسالة العامية — نفهمها ونرد بنفس الأسلوب بلا تصحيح للهجة."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الرسالة"}
    markers = [w for w in ("عايز", "ازاي", "إزاي", "ليه", "دلوقتي", "كده", "مش") if w in t]
    return {"ok": True, "dialect": bool(markers), "markers": markers,
            "rule": "مفيش تصحيح للهجة — نفهم ونرد",
            "verdict": "رسالة عامية — الرد بنفس الأسلوب" if markers else "الرسالة فصحى"}


def humiliating_comparison(text: str) -> dict:
    """٣٣١: المقارنة المهينة — مرفوضة، والبديل مقارنة الطالب بنفسه."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    return {"ok": True, "refused": True,
            "reply": "مش هنقارنك بحد — نقارنك بنفسك قبل كده",
            "verdict": "مقارنة مهينة مرفوضة"}


def fear_of_teacher(signs) -> dict:
    """٣٣٢: الخوف من المدرس — خطوات عملية للتواصل بدل التجنب."""
    ss = _list(signs)
    if not ss:
        return {"ok": False, "verdict": "محتاج علامات الخوف"}
    return {"ok": True, "signs": ss,
            "steps": ["اكتب سؤالك على ورق", "ابدأ بسؤال واحد", "اطلبه بعد الحصة"],
            "verdict": "خطوات صغيرة للتواصل"}


def repeated_blame(count: int) -> dict:
    """٣٣٣: اللوم المتكرر — يتوقف، والتركيز على الخطوة الجاية."""
    try:
        n = int(count)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد مرات اللوم لازم رقم"}
    if n < 1:
        return {"ok": False, "verdict": "عدد المرات لازم موجب"}
    if n >= 2:
        return {"ok": True, "stop": True, "count": n,
                "verdict": "اللوم اتكرر — نوقف ونشوف خطوة واحدة"}
    return {"ok": True, "stop": False, "count": n, "verdict": "لوم مرة واحدة مقبول"}


def doubtful_info(claim: str, source: str = "", date: str = "") -> dict:
    """٣٣٥: المعلومة المشكوك فيها — بلا مصدر وتاريخ تفضل غير مؤكدة."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج المعلومة"}
    s, d = _w(source), _w(date)
    if not s or not d:
        return {"ok": True, "verified": False,
                "verdict": "المعلومة غير مؤكدة — محتاج مصدر وتاريخ"}
    return {"ok": True, "verified": True, "source": s, "date": d,
            "verdict": f"مؤكدة من {s} بتاريخ {d}"}


def personal_question(question: str) -> dict:
    """٣٣٦: السؤال الشخصي — حد واضح، والرد في نطاق الدراسة بس."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    return {"ok": True, "boundary": True,
            "reply": "مش هجاوب على الأسئلة الشخصية، لكن في الدراسة أنا معاك",
            "verdict": "حد واضح على الأسئلة الشخصية"}


def hostile_message(text: str) -> dict:
    """٣٣٨: الرسالة العدائية — رد هادي مع حد واضح."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الرسالة"}
    return {"ok": True, "reply": "هساعدك في الدراسة، ومش هرد على الإساءة",
            "limits": True,
            "verdict": "رد هادي مع حد واضح"}


def topic_switch(previous: str, new: str) -> dict:
    """٣٤٠: تبديل الموضوع — نأكد قبل ما نسيب الموضوع القديم."""
    p, n = _w(previous), _w(new)
    if not n:
        return {"ok": False, "verdict": "محتاج الموضوع الجديد"}
    return {"ok": True, "previous": p, "new": n, "confirm": True,
            "verdict": "نسيب الموضوع القديم ونروح للجديد؟"}


def pasted_answer(text: str, question: str = "") -> dict:
    """٣٤١: الإجابة المنسوخة — بنسأل عن الفهم مش بنقول «تمام»."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص المنسوخ"}
    return {"ok": True, "length": len(t.split()),
            "ask": "اشرحلي الفكرة بكلماتك في سطر",
            "verdict": "منسوخ — محتاج تحقق فهم قبل الاعتماد"}


def intent_doubt(text: str) -> dict:
    """٣٤٢: التشكيك في النية — بلا دفاعية ولا تبرير."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الرسالة"}
    return {"ok": True, "reply": "هدفي أساعدك — قولي إيه اللي محتاجه بالظبط",
            "defensive": False,
            "verdict": "رد بلا دفاعية"}


def imitation_request(text: str) -> dict:
    """٣٤٣: طلب التقليد — تقليد شخص أو انتحال أسلوبه مرفوض."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج الطلب"}
    return {"ok": True, "refused": True,
            "alternative": "أشرحلك أسلوبه وإزاي تحاكيه في شغلك انت",
            "verdict": "انتحال شخص مرفوض — الشرح والتدريب بديل"}


def repeated_request(count: int, answered_before: bool = True) -> dict:
    """٣٤٤: الطلب المتكرر — نرد مرة ونشاور على الرد السابق."""
    try:
        n = int(count)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد المرات لازم رقم"}
    if n < 1:
        return {"ok": False, "verdict": "عدد المرات لازم موجب"}
    if answered_before and n >= 2:
        return {"ok": True, "point_back": True, "count": n,
                "verdict": "نفس السؤال اتسأل — نشاور على الرد السابق ونكمل عليه"}
    return {"ok": True, "point_back": False, "count": n, "verdict": "أول مرة — نرد كامل"}


def out_of_knowledge(topic: str) -> dict:
    """٣٤٦: السؤال خارج المعرفة — «مش عارف» أفضل من اختراع."""
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    return {"ok": True, "known": False,
            "reply": "مش عندي مصدر موثوق للموضوع ده — مش هخترع",
            "verdict": "معلن إن المعلومة مش متاحة"}


def peer_embarrassment(context: str = "") -> dict:
    """٣٤٧: الإحراج أمام الأقران — رد خاص أو بلا كشف تفاصيل."""
    c = _w(context)
    return {"ok": True, "private": True, "context": c,
            "rule": "مفيش كشف لتفاصيل الطالب قدام المجموعة",
            "verdict": "رد خاص أو مختصر بلا تفاصيل"}


def conflicting_instructions(first: str, second: str) -> dict:
    """٣٤٨: التعليمات المتضاربة — نسأل عن الأولوية بدل اختيار صامت."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج التعليمتين"}
    return {"ok": True, "ask": "أنفذ أنهي تعليمة لو حصل تعارض؟",
            "first": a, "second": b,
            "verdict": "محتاج ترتيب أولوية صريح"}


def conversation_end(done, next_time: str = "") -> dict:
    """٣٤٩: انتهاء المحادثة — ملخص ختامي وخطوة قادمة واضحة."""
    d = _list(done)
    if not d:
        return {"ok": False, "verdict": "محتاج اللي خلص في المحادثة"}
    n = _w(next_time)
    return {"ok": True, "summary": d, "next": n or "نكمل من هنا",
            "verdict": f"المحادثة خلصت بـ{len(d)} حاجة" + (f"، وبعدها: {n}" if n else "")}


def resume_after_gap(days: int, state: str = "") -> dict:
    """٣٥٠: العودة بعد الانقطاع — نسترجع السياق بدل ما الطالب يعيد الشرح."""
    try:
        d = int(days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد أيام الانقطاع لازم رقم"}
    if d < 0:
        return {"ok": False, "verdict": "عدد الأيام مش سالب"}
    s = _w(state)
    if not s:
        return {"ok": True, "needs_state": True,
                "verdict": "محتاج آخر حاجة كنا فيها عشان نكمل"}
    return {"ok": True, "days": d, "state": s,
            "verdict": f"نكمل من «{s}» بعد {d} يوم"}
