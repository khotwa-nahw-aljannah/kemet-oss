"""المسار الموسوم «من معرفتي العامة» مايخترعش أرقام ولا وحدات.

١٧ ديسمبر ٢٠٢٦: «1 يين = 100 فا»، «1 ينا ≈ ٢٠ جنيه مصري»، «1 يوا = 0.01
من الين» — أربع إجابات من ثلاث عشرة.
"""
import pytest

from app.brain import general_answer_guard as G

INVENTED = [
    "العملة الرسمية في اليابان هي الين الياباني. وفيها الفا (1 يين = 100 فا) و(1 يين = 1000 سن).",
    "الين الياباني هو عملة اليابان، ومقدّر تقريبي: 1 ينا ≈ ٢٠ جنيه مصري تقريبًا.",
    "الين الياباني هو العملة الرسمية في اليابان. وفيها يوا (1 يوا = 0.01 من الين).",
]


@pytest.mark.parametrize("answer", INVENTED)
def test_no_number_survives_in_a_general_knowledge_answer(answer):
    kept = G.trim("إيه عملة اليابان؟", answer)
    assert kept
    assert not any(ch.isdigit() for ch in kept)
    for word in ("فا", "يوا", "≈", "="):
        assert word not in kept


def test_the_asked_fact_survives():
    kept = G.trim("إيه عملة اليابان؟", "عملة اليابان هي الين الياباني.")
    assert "الين" in kept
