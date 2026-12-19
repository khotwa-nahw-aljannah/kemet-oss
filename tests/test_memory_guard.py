"""حارس السنة الدراسية: يرفض الغلط، وميرفضش الصيغ اللي أحمد بيستخدمها فعلًا.

الدرس اللي الملف ده بيحرسه: الحارس كان بيرفض «ثالثة ثانوي» و«ثالثة ثانوية»
وهي نفس «تالتة ثانوي» بالفصحى — يعني كان بيرفض كلام صح عن أحمد. الحارس اللي
بيرفض الصح أسوأ من مفيش حارس، لأنه بيمنع الذاكرة تشتغل.
"""

import pytest

from app.memory_facts import conflicting_claim

CORRECT = [
    "أحمد في تالتة ثانوي أزهر",
    "أنا في تالتة ثانوي",
    "تالتة ثانوي أزهري",
    "ثالثة ثانوي",
    "ثالثة ثانوي أزهر",
    "ثالثة ثانوية",
    "انا فى تالته ثانوى",
    "3 ثانوي",
    "الصف الثالث الثانوي",
    "أحمد في تالتة ثانوي أزهر — دفعة ٢٠٢٧ — وبيذاكر فيزياء بعد المغرب",
    "بيحب الكيميا",
]

WRONG_YEAR = [
    "أحمد في تانية ثانوي",
    "هو في أولى ثانوي",
    "أنا في تانية ثانوية",
]

# الدفعة بتترفض لما الكلام يبقى عن المدرسة، وده المقصود: «امتحان ٢٠٢٤» أو
# «مسألة من ٢٠٢٣» مش ادعاء عن دفعة، ومينفعش يترفض.
WRONG_COHORT = [
    "أحمد في ثانوي دفعة ٢٠٢٥",
    "ثانوي أزهر دفعة 2024",
]


@pytest.mark.parametrize("text", CORRECT)
def test_correct_phrasings_are_accepted(text):
    assert conflicting_claim(text) is None


@pytest.mark.parametrize("text", WRONG_YEAR)
def test_a_different_year_is_still_refused(text):
    message = conflicting_claim(text)
    assert message and "تالتة ثانوي أزهر" in message


@pytest.mark.parametrize("text", WRONG_COHORT)
def test_a_different_cohort_is_still_refused(text):
    message = conflicting_claim(text)
    assert message and "٢٠٢٧" in message
