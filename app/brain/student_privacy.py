"""خصوصية الطالب على جهاز مشترك + أذونات بين الطلاب (زاوية الخصوصية والأذونات).

البنود: #G-1362 إخفاء الردود التفصيلية · #G-1366 وضع قراءة بلا درجات ·
#G-1370 رمز مرور للعمليات الحساسة · #G-1371 إخفاء سجل الأخطاء في وضع العائلة ·
#C-1201 هوية الطالب المستمرة · #C-1207 محو البيانات المتسلسل.

المبدأ: **الرفض هو الافتراضي**. أي حد تاني غير صاحب الحساب مايشوفش درجات ولا
أخطاء ولا سجل أداء. ووضع العائلة بيشيل الأرقام من العرض، والعمليات الحساسة
(سجل الأداء · تغيير الإعدادات · تصدير البيانات) بتحتاج رمز مرور.
"""
from __future__ import annotations

import hashlib
import hmac

# العمليات اللي محتاجة رمز مرور — أي حاجة بتطلّع بيانات أو بتغيّر إعداد.
SENSITIVE = ("performance_history", "settings_change", "export_data", "delete_account")

# وضع العائلة **قايمة مفتوحة**: الحقول دي بس هي اللي بتظهر، وأي حقل جديد
# (حتى لو اسمه مسمّاش هنا) بيتخفي افتراضيًا — عشان حقل درجة جديد مايتسرّبش.
FAMILY_SAFE = ("attendance", "name", "class", "section", "date", "time",
               "الحضور", "الاسم", "الفصل", "التاريخ", "الوقت", "المادة")

# الحقول اللي تخص صاحب الحساب بس — مفيش أي دور تاني بيشوفها.
PRIVATE_FIELDS = ("phone", "answers", "turns", "weak_topics", "score",
                  "الهاتف", "الإجابات", "الدرجة")

ROLE_SCOPE = {
    "student": ("self",),
    "parent": ("self", "child_summary"),
    "teacher": ("self", "class_summary"),
}


class Denied(PermissionError):
    """طلب بيانات حد تاني من غير إذن."""


def can_view(role: str, *, is_self: bool, field: str = "", consent: bool = False) -> bool:
    """هل الدور ده يشوف الحقل ده؟ الافتراضي لا."""
    role = str(role or "").strip().lower()
    if is_self:
        return True
    if field in PRIVATE_FIELDS and not consent:
        return False
    if role == "parent":
        return field in ("child_summary", "attendance", "summary")
    if role == "teacher":
        return field in ("class_summary", "attendance", "summary")
    return False


def family_view(payload: dict) -> dict:
    """عرض وضع العائلة: اللي في القايمة المفتوحة بيظهر، وأي حقل تاني بيتخفي."""
    cleaned = {}
    for key, value in (payload or {}).items():
        name = str(key).lower()
        if any(safe in name for safe in FAMILY_SAFE):
            cleaned[key] = value
        else:
            cleaned[key] = "مخفي في وضع العائلة"
    return cleaned


def hash_pin(pin: str, salt: str = "kemet") -> str:
    """بصمة رمز المرور — الرمز نفسه مايتخزنش ولا يترجع."""
    return hashlib.sha256(f"{salt}:{str(pin or '')}".encode("utf-8")).hexdigest()


def check_pin(pin: str, stored_hash: str, salt: str = "kemet") -> bool:
    return hmac.compare_digest(hash_pin(pin, salt), str(stored_hash or ""))


def require_pin(action: str, pin_ok: bool) -> None:
    """العملية الحساسة بترمي Denied لو مفيش رمز صح — مش بترجع False بهدوء."""
    if str(action) not in SENSITIVE:
        return
    if not pin_ok:
        raise Denied("العملية دي محتاجة رمز المرور.")


def erase_plan(user_id: str) -> list[str]:
    """محو متسلسل (#C-1207): كل الجداول اللي فيها بيانات الطالب بالترتيب."""
    owner = str(user_id)
    return [
        f"kemet_turns.user_id={owner}",
        f"kemet_user_facts.user_id={owner}",
        f"kemet_session_summaries.user_id={owner}",
        f"kemet_pending_questions.user_id={owner}",
        f"kemet_learning_outcomes.user_id={owner}",
        f"kemet_identities.user_id={owner}",
        f"kemet_reply_attempts.user_id={owner}",
    ]
