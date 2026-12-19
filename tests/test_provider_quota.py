"""حارس الحصة: الطالب يشوف كلام مفهوم، والسؤال يتسجل، ومفيش محاولة عبثية."""

from __future__ import annotations

from app.brain import provider_quota


def test_quota_marker_is_recognised_from_the_real_provider_text():
    # النص اللي كلاودفلير رجّعه فعلًا ١٦ ديسمبر ٥:٣٨ص
    real = ('كلاودفلير رفض الطلب: {"errors":[{"message":"AiError: you have used up '
            'your daily free allocation of 10,000 neurons, please upgrade"}]}')
    assert provider_quota.looks_like_quota(real)
    assert not provider_quota.looks_like_quota("كلاودفلير ماردّش قبل المهلة.")


def test_student_line_has_no_provider_detail():
    # الجملة اتغيّرت ١٧ ديسمبر بقرار (بقت تقول ميعاد رجوع الحصة)، والتست
    # كان لسه بيدوّر على صيغة قديمة. القاعدة اللي بتتحرس هي نفسها: مفيش أي
    # تفصيل مزوّد ولا كود خطأ في وش الطالب. (١٩ ديسمبر ٢٠٢٦)
    line = provider_quota.STUDENT_LINE
    assert "السعة" in line or "الحصة" in line
    assert "بترجع" in line or "هترجع" in line
    for word in ("neurons", "quota", "allocation", "Cloudflare", "كلاودفلير",
                 "429", "4006", "Workers Paid"):
        assert word not in line


def test_cooldown_marks_then_resets():
    provider_quota.reset()
    assert not provider_quota.exhausted()
    provider_quota.mark_exhausted(seconds=60)
    assert provider_quota.exhausted()
    provider_quota.reset()
    assert not provider_quota.exhausted()
