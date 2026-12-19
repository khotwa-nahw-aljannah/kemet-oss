"""هل الطلب جاي من حساب تحقيق؟ وحماية حصة الطالب منه.

١٨ ديسمبر ٢٠٢٦: تحقيق القبول كان بيسأل شات التطبيق بنفس الأسئلة، وكل سؤال
كان بياخد بحث مدفوع من الأربعة اللي الطالب عنده في اليوم. وحارس الرؤية
القديم كان بيدوّر على `user.email`، والمستخدم المصادَق عليه معندوش إيميل
أصلًا — يعني نص الحارس ماكانش بيشتغل خالص.

المصدر الوحيد للحقيقة هو الإيميل المخزّن في `public.kemet_users`، وأي حساب
على example.com (نطاق محجوز للاختبار) أو إيميل في KEMET_TEST_ACCOUNTS
بيتعدّي تحقيق.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

from sqlalchemy import text

from app import search_budget

# نفس العلم بيستخدمه مسار الموديل كمان، عشان التحقيق ماياخدش من مزوّدات
# الطالب. (١٨ ديسمبر ٢٠٢٦)
PROBE = search_budget.PROBE

# افتراضيًا التحقيق بيمشي على المزوّدات الرخيصة. القياس على نفس سلسلة
# الطالب محتاج يفتح العلم ده صراحةً. (١٨ ديسمبر ٢٠٢٦)
PROBE_REAL_CHAIN: ContextVar[bool] = ContextVar("kemet_probe_real_chain", default=False)

# حساب التحقيق نفسه، مش وضع القياس. بيتقرا في مسار الموديل عشان حساب
# اختبار مايلمسش المزوّد اللي شغال للطالب. (١٨ ديسمبر ٢٠٢٦)
PROBE_ACCOUNT: ContextVar[bool] = ContextVar("kemet_probe_account", default=False)


@contextmanager
def real_chain_scope(active: bool) -> Iterator[None]:
    token = PROBE_REAL_CHAIN.set(bool(active))
    try:
        yield
    finally:
        PROBE_REAL_CHAIN.reset(token)


async def is_probe_account(session: Any, user: Any) -> bool:
    """True لو الحساب حساب تحقيق — من الإيميل المخزّن، مش من كائن الجلسة."""
    from app import model_registry

    account_id = getattr(user, "id", None) or getattr(user, "user_id", None)
    if account_id is None:
        return False
    row = (await session.execute(
        text("SELECT email FROM public.kemet_users WHERE id = :i"),
        {"i": account_id},
    )).first()
    email = str(row[0] if row else "").strip().lower()
    if not email:
        return False
    return email.endswith("@example.com") or model_registry.credential_for(email) == "test"


@contextmanager
def probe_scope(active: bool) -> Iterator[None]:
    """جوّه البلوك ده، البحث ماياخدش من حصة الطالب."""
    token = search_budget.PROBE.set(bool(active))
    account_token = PROBE_ACCOUNT.set(bool(active))
    try:
        yield
    finally:
        search_budget.PROBE.reset(token)
        PROBE_ACCOUNT.reset(account_token)
