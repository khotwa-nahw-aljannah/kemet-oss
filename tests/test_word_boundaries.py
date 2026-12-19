"""كلمة جوه كلمة: نفس الغلطة في حارسين تانيين.

«حلو اوي اوي» كان بيتقرا أمر «حل» فكيميت يطلب نص المسألة من رسالة مدح.
و«ممكن تستخدم تطبيق قران عادي» بيتقرا سؤال ديني بسبب «القران».
الاتنين من رسايله الحقيقية، مش من خيالي.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import question_guard
from app.brain import sharia_gate


def test_praise_is_not_a_request_to_solve_anything():
    assert question_guard.clarifying_question("حلو اوي اوي") is None
    assert question_guard.clarifying_question("حلو قوي والله") is None


def test_a_bare_solve_command_still_asks_for_the_problem():
    assert question_guard.clarifying_question("حل") is not None
    assert question_guard.clarifying_question("حللي") is not None


def test_talking_about_a_quran_app_is_not_a_religious_question():
    assert not sharia_gate.classify("ممكن تستخدم تطبيق قران عادي وتحط عليه الورد")["religious"]
    assert not sharia_gate.classify("إوعى تكون الدنيا شغلاك، ووسط كل ده افتكر القرآن")["religious"]


def test_a_ruling_question_about_reading_the_quran_is_still_religious():
    assert sharia_gate.classify("حكم قراءة القرآن للحائض")["religious"]
    assert sharia_gate.classify("إيه حكم قراءة القرآن في الصلاة؟")["religious"]
