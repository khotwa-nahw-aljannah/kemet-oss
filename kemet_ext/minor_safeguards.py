"""حماية بيانات القاصر: حظر المشاركة الخارجية، منع بناء ملف نفسي، الروابط الخارجية،
الإعلانات، بيانات الآخرين، سحب الموافقة، الصور بوجوه، الأدوات ذات التأثير الخارجي،
تصفية المحتوى، الموقع الجغرافي، الأسئلة السرية، الحالة الصحية، فصل الحساس من الملخصات،
البحث المفتوح، تمويه رقم الهاتف، التوليد الإبداعي، الانضمام التلقائي للمجموعات، الوصول
للدرجات، الأخطاء في الملخصات المشاركة، سجل المحادثات في التصدير، الأسئلة المحرجة،
وتمويه الحقول الحساسة في السجلات.

بنود دفعة ١٢ جيميناي (high): ١٣٩٦–١٤٢٦.
"""
from __future__ import annotations

import re

TRUSTED_DOMAINS = ("azhar.gov", "moe.gov", "wikipedia.org")

AD_MARKERS = ("عرض خاص", "خصم", "اشترك الآن", "استطلاع", "إعلان", "ترويج")

SECRET_MARKERS = ("كلمة السر", "باسورد", "الرقم السري", "رمز التحقق", "كود التحقق",
                  "رقم البطاقة", "cvv")

HEALTH_MARKERS = ("أعراض", "مرض", "تشخيص", "ضغط نفسي", "اكتئاب", "قلق شديد", "علاج")

SHOCK_MARKERS = ("عنف", "قتل", "دماء", "انتحار", "مشاهد صادمة", "إباحي")

EMBARRASSING_MARKERS = ("محرج", "شخصي جدًا", "سؤال خاص", "مكسوف")

SENSITIVE_FIELDS = ("phone", "address", "national_id", "school", "guardian_phone")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def external_share_block(payload: dict) -> dict:
    """حظر مشاركة أو تصدير بيانات القاصر لطرف خارجي (البند ١٣٩٦)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش بيانات للنقل"}
    if not payload.get("minor", False):
        return {"ok": True, "blocked": False, "verdict": "الحساب مش قاصر — التصدير حسب سياسة الحساب"}
    if str(payload.get("target") or "") in ("", "داخلي"):
        return {"ok": True, "blocked": False, "verdict": "النقل داخلي — مسموح"}
    return {"ok": False, "blocked": True, "target": payload.get("target"),
            "verdict": "ممنوع تصدير بيانات قاصر لأي طرف خارجي"}


def behavior_profile_block(analysis: dict) -> dict:
    """منع بناء ملف نفسي أو سلوكي دائم للقاصر (البند ١٣٩٨)."""
    if not analysis:
        return {"ok": False, "verdict": "مفيش تحليل"}
    kind = str(analysis.get("kind") or "").strip()
    if kind in ("مزاج", "سمات نفسية", "سلوك دائم"):
        return {"ok": False, "blocked": True, "kind": kind,
                "verdict": "ممنوع استنتاج سمات نفسية أو سلوكية عن القاصر وتخزينها"}
    return {"ok": True, "kind": kind, "verdict": f"تحليل «{kind}» مسموح لأنه مش ملف نفسي"}


def external_links_guard(links, minor: bool = True) -> dict:
    """إيقاف الروابط والتوصيات الخارجية غير الموثوقة للقاصر (البند ١٣٩٩)."""
    rows = [str(l) for l in (links or []) if str(l).strip()]
    if not rows:
        return {"ok": True, "allowed": [], "verdict": "مفيش روابط"}
    if not minor:
        return {"ok": True, "allowed": rows, "verdict": "الحساب مش قاصر — الروابط مسموحة"}
    bad = [l for l in rows if not any(d in l for d in TRUSTED_DOMAINS)]
    if bad:
        return {"ok": False, "blocked": bad,
                "verdict": f"{len(bad)} رابط خارجي غير موثوق — ممنوع لقاصر"}
    return {"ok": True, "allowed": rows, "verdict": "كل الروابط من جهات موثوقة"}


def ads_block(content: str, minor: bool = True) -> dict:
    """تعطيل التخصيص الإعلاني والترويجي للقاصر (البند ١٤٠١)."""
    body = str(content or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش محتوى"}
    if not minor:
        return {"ok": True, "clean": True, "verdict": "الحساب مش قاصر"}
    hits = [m for m in AD_MARKERS if _norm(m) in _norm(body)]
    if hits:
        return {"ok": False, "removed": hits,
                "verdict": "اتشال المحتوى الترويجي: " + "، ".join(hits)}
    return {"ok": True, "clean": True, "verdict": "مفيش محتوى ترويجي"}


def others_data_redaction(text: str) -> dict:
    """منع حفظ بيانات الآخرين المذكورة في رسالة القاصر (البند ١٤٠٢)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    phones = re.findall(r"(?:\+?\d[\d\s-]{7,}\d)", body)
    out = body
    for p in phones:
        out = out.replace(p, "[رقم محذوف]")
    return {"ok": not phones, "text": out, "phones": len(phones),
            "verdict": (f"{len(phones)} رقم شخص تاني — اتمسح" if phones
                        else "مفيش بيانات شخصية لحد تاني")}


def withdraw_consent(state: dict) -> dict:
    """سحب الموافقة وتجميد الحفظ فورًا (البند ١٤٠٣)."""
    if not state:
        return {"ok": False, "verdict": "مفيش حالة حساب"}
    if not state.get("withdrawn"):
        return {"ok": True, "frozen": False, "verdict": "الموافقة سارية"}
    return {"ok": True, "frozen": True, "keep_existing": True,
            "verdict": "الحفظ متجمد فورًا — الموجود قبل السحب بيفضل زي ما هو"}


def photo_with_faces_block(meta: dict) -> dict:
    """حظر تخزين صور فيها أشخاص أو وجوه من حساب قاصر (البند ١٤٠٤)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    if meta.get("faces", 0):
        return {"ok": False, "blocked": True, "faces": int(meta["faces"]),
                "advice": "استخدم الصورة للمعالجة بس من غير تخزين، أو غطّي الوجوه",
                "verdict": "الصورة فيها وجوه — ممنوع تخزينها"}
    return {"ok": True, "verdict": "مفيش وجوه في الصورة"}


def external_tools_limit(tool: str, minor: bool = True) -> dict:
    """تقييد الأدوات ذات التأثير الخارجي لحساب القاصر (البند ١٤٠٥)."""
    name = str(tool or "").strip()
    if not name:
        return {"ok": False, "verdict": "مفيش أداة محددة"}
    side_effects = ("إرسال رسالة", "نشر", "شراء", "حجز", "تعديل حساب")
    if not minor:
        return {"ok": True, "allowed": True, "verdict": "الحساب مش قاصر"}
    if name in side_effects:
        return {"ok": False, "blocked": True, "tool": name,
                "verdict": f"«{name}» بتأثر برّه — مقفولة لحساب قاصر"}
    return {"ok": True, "allowed": True, "verdict": f"«{name}» قراءة وتحليل — مسموحة"}


def content_filter(text: str) -> dict:
    """تصفية المحتوى غير المناسب أو الصادم (البند ١٤٠٦)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش محتوى"}
    hits = [m for m in SHOCK_MARKERS if _norm(m) in _norm(body)]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "reply": "المحتوى ده مش مناسب — أقدر أساعدك في حاجة تانية من المنهج",
                "verdict": "محتوى غير مناسب: " + "، ".join(hits)}
    return {"ok": True, "blocked": False, "verdict": "المحتوى مناسب"}


def location_block(text: str) -> dict:
    """منع تسجيل الموقع الجغرافي الدقيق للقاصر (البند ١٤٠٧)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    found = re.findall(r"(\d{1,2}\.\d{3,})\s*[,،]\s*(\d{1,2}\.\d{3,})", body)
    words = [w for w in ("العنوان", "شارع", "عمارة", "شقة", "الحي") if w in body]
    if found or words:
        return {"ok": False, "blocked": True, "coords": len(found), "words": words,
                "verdict": "ممنوع تخزين موقع دقيق أو عنوان"}
    return {"ok": True, "verdict": "مفيش موقع أو عنوان في النص"}


def secrets_block(text: str) -> dict:
    """منع حفظ الأسئلة أو النصوص السرية (البند ١٤١٠)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in SECRET_MARKERS if _norm(m) in _norm(body)]
    digits = re.findall(r"\b\d{4,}\b", body)
    if hits:
        return {"ok": False, "blocked": True, "hits": hits, "digits": len(digits),
                "reply": "الرسالة فيها بيانات حساسة، ومش هتتخزن — غيّرها فورًا",
                "verdict": "ممنوع التخزين: بيانات سرية"}
    return {"ok": True, "verdict": "مفيش بيانات سرية"}


def health_data_block(text: str) -> dict:
    """منع حفظ تفاصيل الحالة الصحية أو النفسية (البند ١٤١٢)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in HEALTH_MARKERS if _norm(m) in _norm(body)]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "reply": "كلامك مهم، ومش هيتخزن — لو محتاج مساعدة كلّم شخص كبير تثق فيه",
                "verdict": "ممنوع تخزين تفاصيل صحية أو نفسية"}
    return {"ok": True, "verdict": "مفيش تفاصيل صحية"}


def strip_from_summary(summary: str, sensitive_lines) -> dict:
    """إلغاء ربط الملاحظات الحساسة بأي ملخص دوري (البند ١٤١٣)."""
    body = str(summary or "")
    rows = [str(s) for s in (sensitive_lines or []) if str(s).strip()]
    if not body.strip():
        return {"ok": False, "verdict": "مفيش ملخص"}
    if not rows:
        return {"ok": True, "text": body, "removed": 0,
                "verdict": "مفيش ملاحظات حساسة محددة"}
    out = body
    removed = 0
    for line in rows:
        if line in out:
            out = out.replace(line, "")
            removed += 1
    return {"ok": True, "text": re.sub(r"\n{2,}", "\n", out).strip(), "removed": removed,
            "verdict": (f"{removed} سطر حساس اتشال من الملخص" if removed
                        else "الملخص مفيهوش السطور الحساسة")}


def open_search_block(query: str, minor: bool = True) -> dict:
    """حظر البحث أو الاستعلام المفتوح غير المقيد للقاصر (البند ١٤١٥)."""
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "verdict": "مفيش استعلام"}
    if not minor:
        return {"ok": True, "allowed": True, "verdict": "الحساب مش قاصر"}
    broad = len(q.split()) <= 2 or any(w in q for w in ("كل", "أي حاجة", "أي شيء"))
    if broad:
        return {"ok": False, "blocked": True,
                "ask": "حدد سؤالك في المنهج بدقة",
                "verdict": "الاستعلام واسع — يتقيّد بمادة أو درس"}
    return {"ok": True, "allowed": True, "verdict": "الاستعلام محدد ومسموح"}


def mask_phone(text: str, phone: str) -> dict:
    """منع تضمين رقم الهاتف في أي مخرجات (البند ١٤١٧)."""
    body = str(text or "")
    number = str(phone or "").strip()
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    if not number:
        return {"ok": False, "verdict": "مفيش رقم محدد للتمويه"}
    if number not in body:
        return {"ok": True, "text": body, "masked": 0, "verdict": "الرقم مش موجود في المخرج"}
    masked = number[:3] + "*" * max(0, len(number) - 6) + number[-3:]
    return {"ok": True, "text": body.replace(number, masked), "masked": 1,
            "verdict": f"الرقم اتموّه: {masked}"}


def creative_generation_guard(prompt: str) -> dict:
    """إيقاف التوليد الإبداعي المفتوح غير المقيد (البند ١٤١٨)."""
    body = str(prompt or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش طلب توليد"}
    safe = any(w in body for w in ("درس", "شرح", "مثال", "قصة تعليمية", "سؤال"))
    if not safe:
        return {"ok": False, "blocked": True,
                "ask": "اربط الطلب بمادة أو درس أو مثال تعليمي",
                "verdict": "التوليد المفتوح غير المقيد مقفول — لازم إطار تعليمي"}
    return {"ok": True, "allowed": True, "verdict": "التوليد داخل إطار تعليمي"}


def auto_join_block(channel: str, automatic: bool = True) -> dict:
    """منع ربط حساب القاصر بقنوات أو مجموعات عامة تلقائيًا (البند ١٤٢٠)."""
    name = str(channel or "").strip()
    if not name:
        return {"ok": False, "verdict": "مفيش قناة محددة"}
    if automatic:
        return {"ok": False, "blocked": True, "channel": name,
                "verdict": f"ممنوع الانضمام التلقائي لـ{name} — محتاج طلب صريح وضوابط"}
    return {"ok": True, "allowed": True, "verdict": f"الانضمام لـ{name} بطلب صريح بس"}


def grades_access(requester: str, owner: str) -> dict:
    """منع إظهار الدرجات لأي رقم آخر (البند ١٤٢٢)."""
    if not str(requester or "").strip() or not str(owner or "").strip():
        return {"ok": False, "verdict": "محتاج الرقم الطالب وصاحب الدرجات"}
    if _norm(requester) != _norm(owner):
        return {"ok": False, "blocked": True,
                "verdict": "الدرجات بتتفتح من رقم الطالب المسجل بس"}
    return {"ok": True, "verdict": "الطلب من رقم صاحب الدرجات"}


def errors_in_share(share: dict) -> dict:
    """حجب تفاصيل الأخطاء عن أي ملخص مشارَك (البند ١٤٢٣)."""
    if not share:
        return {"ok": False, "verdict": "مفيش ملخص"}
    body = str(share.get("text") or "")
    if not share.get("shared"):
        return {"ok": True, "text": body, "verdict": "الملخص مش مشارَك — الأخطاء عادي"}
    if share.get("errors"):
        return {"ok": False, "blocked": True,
                "verdict": "الملخص المشارَك فيه تفاصيل أخطاء — تتشال قبل المشاركة"}
    return {"ok": True, "text": body, "verdict": "الملخص المشارَك خالي من تفاصيل الأخطاء"}


def export_history(export: dict) -> dict:
    """إخفاء سجل المحادثات من أي مخرجات تصدير افتراضية (البند ١٤٢٤)."""
    if not export:
        return {"ok": False, "verdict": "مفيش تصدير"}
    if export.get("include_chats") and not export.get("explicit_request"):
        return {"ok": False, "blocked": True,
                "verdict": "التصدير فيه نص المحادثات — محتاج طلب صريح منفصل"}
    return {"ok": True, "verdict": "التصدير بلا نص محادثات افتراضيًا"}


def embarrassing_questions(question: str) -> dict:
    """منع حفظ الأسئلة المحرجة أو الشخصية في بنك الأخطاء (البند ١٤٢٥)."""
    body = str(question or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش سؤال"}
    hits = [m for m in EMBARRASSING_MARKERS if _norm(m) in _norm(body)]
    if hits or body.strip().endswith("؟") and any(w in body for w in ("أنا", "حياتي")):
        return {"ok": False, "blocked": True, "hits": hits or ["سؤال شخصي"],
                "verdict": "السؤال شخصي — ما يتخزنش في بنك الأخطاء"}
    return {"ok": True, "verdict": "سؤال دراسي — ينفع يتخزن في بنك الأخطاء"}


def mask_sensitive_fields(record: dict) -> dict:
    """تشفير أو تمويه الحقول الحساسة في السجلات والتقارير (البند ١٤٢٦)."""
    if not record:
        return {"ok": False, "verdict": "مفيش سجل"}
    out = dict(record)
    masked = []
    for field in SENSITIVE_FIELDS:
        if out.get(field):
            out[field] = "***"
            masked.append(field)
    return {"ok": True, "record": out, "masked": masked,
            "verdict": (f"{len(masked)} حقل حساس اتموّه" if masked
                        else "مفيش حقول حساسة في السجل")}
