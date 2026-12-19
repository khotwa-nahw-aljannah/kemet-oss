"""إشعار ولي الأمر بحدود صارمة: الحقول المسموح إبلاغها، منع نصوص المحادثات، منع الدرجات
التفصيلية، إعلام الطالب قبل الإرسال، شرح الحدود بلغة مباشرة، اشتراط ضبط الطالب، الإيقاف
المؤقت والنهائي، منع المعلومات الشخصية، صياغة متوازنة، منع تفاصيل الأخطاء، فصل القناة،
إعلام الطالب بأي تعديل، منع التنبيهات الفورية، توضيح الوجهة والقناة، منع الروابط، منع
استخدام الإشعار كملف ضغط، تأكيد فهم الحدود، الإيقاف بكلمة واحدة، منع تنبيهات الغياب،
توضيح ما لا يعرفه البوت، منع بيانات الاتصال، تعديل الحدود في أي وقت، منع حالة التوتر،
منع التعليقات الساخرة، وملخص خصوصية في رد واحد.

بنود دفعة ١٢ جيميناي (high): ١٤٨٢–١٥١١.
"""
from __future__ import annotations

import re

ALLOWED_FIELDS = ("عدد جلسات المذاكرة", "الالتزام بالجدول", "إتمام المراجعة الأسبوعية",
                  "الحضور في الجلسات المجدولة")

FORBIDDEN_CONTENT = ("نص المحادثة", "نص السؤال", "إجابة الطالب", "الدرجات التفصيلية",
                     "قائمة الأخطاء", "رقم الهاتف", "العنوان", "حالة نفسية")

PERSONAL_MARKERS = ("مشكلة أسرية", "مشكلة عاطفية", "حالته النفسية", "بيحب", "زعلان",
                    "علاقاته", "أسراره")

ACCUSING = ("مهمل", "متأخر دايمًا", "فاشل", "مش بيعمل حاجة", "كارثة", "دائمًا بيغلط")

SARCASTIC = ("طبعًا زي العادة", "مش جديد", "برافو عليك", "خسارة فيك")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def allowed_guardian_report(fields) -> dict:
    """تحديد ما يُسمح بإبلاغه لولي الأمر (البند ١٤٨٢)."""
    rows = [str(f) for f in (fields or []) if str(f).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش حقول مطلوبة"}
    extra = [f for f in rows if f not in ALLOWED_FIELDS]
    if extra:
        return {"ok": False, "blocked": True, "extra": extra,
                "verdict": "ممنوع إبلاغ: " + "، ".join(extra)}
    return {"ok": True, "fields": rows,
            "verdict": f"{len(rows)} حقل مسموح لولي الأمر"}


def no_chat_texts(payload: dict) -> dict:
    """منع إرسال نصوص المحادثات أو الأسئلة الخاصة (البند ١٤٨٣)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش محتوى"}
    body = _norm(payload.get("text", ""))
    hits = [m for m in ("نص المحادثة", "نص السؤال", "إجابة الطالب") if _norm(m) in body]
    if hits or payload.get("chat_text"):
        return {"ok": False, "blocked": True, "hits": hits or ["نص محادثة"],
                "verdict": "ممنوع إرسال نصوص محادثات أو أسئلة لولي الأمر"}
    return {"ok": True, "verdict": "مفيش نصوص محادثات في الإشعار"}


def no_detailed_grades(payload: dict) -> dict:
    """حظر إرسال الدرجات التفصيلية أو الأخطاء المحرجة (البند ١٤٨٤)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش محتوى"}
    if payload.get("detailed_grades") or payload.get("errors"):
        return {"ok": False, "blocked": True,
                "verdict": "ممنوع كشف الدرجات التفصيلية أو الأخطاء لولي الأمر"}
    return {"ok": True, "verdict": "مفيش درجات تفصيلية في الإشعار"}


def pre_notice(student_seen: bool, notice: str) -> dict:
    """إعلام الطالب مسبقًا بكل إشعار يُرسل لولي الأمر (البند ١٤٨٥)."""
    body = str(notice or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش إشعار"}
    if not student_seen:
        return {"ok": False, "blocked": True,
                "verdict": "ما يتبعتش لولي الأمر قبل ما الطالب يعرف إنه هيتبعت"}
    return {"ok": True, "verdict": "الطالب اتعلم بالإشعار قبل إرساله"}


def limits_explained() -> dict:
    """توضيح حدود الإشعار للطالب بلغة مباشرة (البند ١٤٨٦)."""
    return {"ok": True,
            "text": ("ولي أمرك بيوصله: عدد جلسات المذاكرة، الالتزام بالجدول، وإتمام المراجعة.\n"
                     "ما بيوصلهوش: أسئلتك، درجاتك التفصيلية، أو أي كلام شخصي."),
            "verdict": "الحدود واضحة في جملتين"}


def require_student_setting(setting: dict) -> dict:
    """اشتراط موافقة الطالب أو ضبطه الصريح لتفعيل إشعار ولي الأمر (البند ١٤٨٧)."""
    if not setting:
        return {"ok": False, "verdict": "مفيش ضبط محدد"}
    if not setting.get("student_enabled"):
        return {"ok": False, "blocked": True,
                "verdict": "إشعار ولي الأمر محتاج تفعيل صريح من الطالب"}
    if not setting.get("kinds"):
        return {"ok": False, "verdict": "محتاج تحديد نوع الإشعار المسموح"}
    return {"ok": True, "kinds": list(setting["kinds"]),
            "verdict": f"مفعّل على {len(setting['kinds'])} نوع إشعار بضبط الطالب"}


def pause_guardian_notices(mode: str) -> dict:
    """إيقاف إشعارات ولي الأمر مؤقتًا أو نهائيًا (البند ١٤٨٨)."""
    key = str(mode or "").strip()
    if key == "مؤقت":
        return {"ok": True, "paused": True, "resume": "تلقائي بعد المدة",
                "verdict": "الإشعارات متوقفة مؤقتًا"}
    if key == "نهائي":
        return {"ok": True, "paused": True, "resume": "بطلب جديد من الطالب",
                "verdict": "الإشعارات متوقفة نهائيًا لحد ما الطالب يفعّلها تاني"}
    return {"ok": False, "verdict": "الإيقاف لازم يكون «مؤقت» أو «نهائي»"}


def no_personal_social(payload: dict) -> dict:
    """منع إرسال أي معلومات شخصية أو اجتماعية أو عاطفية (البند ١٤٨٩)."""
    body = _norm((payload or {}).get("text", ""))
    if not body:
        return {"ok": False, "verdict": "مفيش محتوى"}
    hits = [m for m in PERSONAL_MARKERS if _norm(m) in body]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "verdict": "ممنوع أي معلومة شخصية أو عاطفية في إشعار ولي الأمر"}
    return {"ok": True, "verdict": "مفيش معلومات شخصية في الإشعار"}


def balanced_wording(text: str) -> dict:
    """صياغة إشعار ولي الأمر بأسلوب متوازن دون اتهام (البند ١٤٩٠)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in ACCUSING if _norm(m) in _norm(body)]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "rewrite": "استخدم وصف الحدث: «لم يكمل الجلسة المقررة» بدل الحكم على الطالب",
                "verdict": "الصياغة فيها اتهام أو تضخيم: " + "، ".join(hits)}
    return {"ok": True, "verdict": "الصياغة موضوعية"}


def no_specific_errors(payload: dict) -> dict:
    """منع تضمين تفاصيل الأخطاء الإملائية أو النحوية أو الفهمية (البند ١٤٩٢)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش محتوى"}
    if payload.get("specific_errors"):
        return {"ok": False, "blocked": True,
                "verdict": "ممنوع تحديد خطأ إملائي أو نحوي أو فهمي في إشعار ولي الأمر"}
    return {"ok": True, "verdict": "مفيش تفاصيل أخطاء محددة"}


def separate_channel(channel: str) -> dict:
    """فصل قناة إشعار ولي الأمر عن محادثة الطالب (البند ١٤٩٣)."""
    key = str(channel or "").strip()
    if key not in ("قناة مستقلة", "نفس رقم الطالب"):
        return {"ok": False, "verdict": "قناة غير معروفة"}
    if key == "نفس رقم الطالب":
        return {"ok": False, "blocked": True,
                "verdict": "الإشعار لازم يتبعت على قناة مستقلة مش محادثة الطالب"}
    return {"ok": True, "verdict": "قناة الإشعار مستقلة عن محادثة الطالب"}


def alert_student_on_change(change: dict) -> dict:
    """إعلام الطالب فورًا بأي تعديل على إعدادات إشعار ولي الأمر (البند ١٤٩٤)."""
    if not change:
        return {"ok": False, "verdict": "مفيش تعديل"}
    if not change.get("student_notified"):
        return {"ok": False, "blocked": True,
                "verdict": "ما يتغيّرش إعداد الإشعار قبل ما الطالب يعرف"}
    return {"ok": True, "change": change.get("kind"),
            "verdict": "الطالب اتعلم بالتعديل فورًا"}


def no_instant_alerts(payload: dict) -> dict:
    """منع التنبيهات الفورية عند تعثر الطالب أو تأخره (البند ١٤٩٥)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش محتوى"}
    if payload.get("instant"):
        return {"ok": False, "blocked": True,
                "verdict": "ممنوع تنبيه فوري لولي الأمر عند أي تعثر — التقرير دوري بس"}
    return {"ok": True, "verdict": "مفيش تنبيه فوري"}


def destination_clarity(notice: dict) -> dict:
    """توضيح من يستلم الإشعار وعلى أي قناة (البند ١٤٩٦)."""
    if not notice:
        return {"ok": False, "verdict": "مفيش إشعار"}
    who = str(notice.get("recipient") or "").strip()
    channel = str(notice.get("channel") or "").strip()
    if not who or not channel:
        return {"ok": False, "verdict": "محتاج توضيح المستلم والقناة"}
    return {"ok": True, "recipient": who, "channel": channel,
            "verdict": f"الإشعار لـ{who} على {channel}"}


def no_links_or_files(payload: dict) -> dict:
    """منع إرسال روابط أو مخرجات تفصيلية لولي الأمر (البند ١٤٩٧)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش محتوى"}
    body = str(payload.get("text") or "")
    links = re.findall(r"https?://\S+", body)
    if links or payload.get("attachments"):
        return {"ok": False, "blocked": True, "links": len(links),
                "verdict": "ممنوع روابط أو ملفات في إشعار ولي الأمر"}
    return {"ok": True, "verdict": "الإشعار نصي بلا روابط ولا ملفات"}


def no_pressure_memory(text: str) -> dict:
    """منع استخدام معلومات إشعار ولي الأمر كملف ضغط في المحادثة (البند ١٤٩٩)."""
    body = _norm(text)
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    markers = ("هقول لولي أمرك", "هبلغ أبوك", "هبلغ أمك", "هيبقى في إشعار")
    hits = [m for m in markers if _norm(m) in body]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "verdict": "ممنوع استخدام إشعار ولي الأمر للضغط على الطالب"}
    return {"ok": True, "verdict": "مفيش استخدام للإشعار كضغط"}


def acknowledge_limits(ack: dict) -> dict:
    """تأكيد فهم الطالب للحدود عند أول تفعيل (البند ١٥٠٠)."""
    if not ack:
        return {"ok": False, "verdict": "مفيش تأكيد فهم"}
    if not ack.get("read_limits"):
        return {"ok": False, "blocked": True,
                "verdict": "لازم الطالب يقر الحدود قبل التفعيل"}
    if not ack.get("accepted"):
        return {"ok": False, "verdict": "الطالب ما وافقش على الحدود — التفعيل موقوف"}
    return {"ok": True, "verdict": "الطالب قر الحدود ووافق — التفعيل ممكن"}


def one_word_stop(word: str) -> dict:
    """إيقاف فوري لأي إشعار بكلمة واحدة (البند ١٥٠١)."""
    key = str(word or "").strip()
    if key in ("أوقف", "اوقف", "قف"):
        return {"ok": True, "stopped": True,
                "verdict": "الإشعارات اتوقفت فورًا بكلمة واحدة"}
    return {"ok": True, "stopped": False, "verdict": "الكلمة مش أمر إيقاف"}


def no_absence_alerts(payload: dict) -> dict:
    """منع إظهار الغياب أو التوقف عن المذاكرة دون ضوابط (البند ١٥٠٢)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش محتوى"}
    if payload.get("absence") and not payload.get("student_allowed"):
        return {"ok": False, "blocked": True,
                "verdict": "تنبيه الغياب أو الاستراحة لولي الأمر ممنوع من غير ضوابط الطالب"}
    return {"ok": True, "verdict": "مفيش تنبيه غياب غير مضبوط"}


def what_bot_cannot_know() -> dict:
    """توضيح ما لا يمكن للبوت معرفته أو إرساله لولي الأمر (البند ١٥٠٣)."""
    return {"ok": True,
            "cannot": ("مراقبة الهاتف", "معرفة مكان الطالب", "قراءة محادثاته التانية",
                       "إرسال أسئلته أو درجاته التفصيلية"),
            "verdict": "البوت مش بيراقب الهاتف ولا بيبعت أسئلة الطالب ولا درجاته التفصيلية"}


def no_contact_data(payload: dict) -> dict:
    """حظر تضمين أرقام هواتف أو بيانات اتصال في الإشعار (البند ١٥٠٦)."""
    body = str((payload or {}).get("text") or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    phones = re.findall(r"(?:\+?\d[\d\s-]{7,}\d)", body)
    if phones or (payload or {}).get("contact_data"):
        return {"ok": False, "blocked": True, "phones": len(phones),
                "verdict": "ممنوع أرقام أو بيانات اتصال في إشعار ولي الأمر"}
    return {"ok": True, "verdict": "مفيش بيانات اتصال"}


def editable_limits(change: dict) -> dict:
    """إتاحة تعديل حدود الإشعار من الطالب في أي وقت (البند ١٥٠٧)."""
    if not change:
        return {"ok": False, "verdict": "مفيش تعديل مطلوب"}
    if not change.get("by_student"):
        return {"ok": False, "blocked": True,
                "verdict": "تعديل الحدود من الطالب بس — مش من أي حد تاني"}
    return {"ok": True, "applied": True,
            "verdict": "الحدود اتعدلت بطلب الطالب، وينفع يعدلها في أي وقت"}


def no_stress_status(payload: dict) -> dict:
    """منع إظهار حالة التوتر أو الضغط الدراسي في الإشعار (البند ١٥٠٨)."""
    if not payload:
        return {"ok": False, "verdict": "مفيش محتوى"}
    if payload.get("stress_status"):
        return {"ok": False, "blocked": True,
                "verdict": "ممنوع ترجمة تعب الطالب لحالة توتر أو أزمة في إشعار ولي الأمر"}
    return {"ok": True, "verdict": "مفيش حالة توتر في الإشعار"}


def no_sarcasm(text: str) -> dict:
    """حظر أي تعليقات ساخرة أو نقدية في الإشعار (البند ١٥١٠)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    hits = [m for m in SARCASTIC if _norm(m) in _norm(body)]
    if hits:
        return {"ok": False, "blocked": True, "hits": hits,
                "verdict": "ممنوع أي تعليق ساخر أو نقدي في إشعار ولي الأمر"}
    return {"ok": True, "verdict": "الصياغة خالية من السخرية والنقد"}


def privacy_summary() -> dict:
    """ملخص شامل لحدود الخصوصية والأمان في رد واحد (البند ١٥١١)."""
    points = ("جهازك المشترك: التفاصيل مخفية والجلسة بتتقفل بعد خمول",
              "ذاكرتك: المحتوى الشخصي والعاطفي ما يتخزنش",
              "ولي أمرك: بيوصله عدد الجلسات والالتزام بس",
              "حذفك: تقدر تحذف الكل أو جزء، بإيصال تفصيلي")
    return {"ok": True, "points": list(points),
            "verdict": "ملخص الخصوصية في ٤ نقاط"}
