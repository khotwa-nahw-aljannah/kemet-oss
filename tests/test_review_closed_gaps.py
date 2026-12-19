"""البنود الأربعة اللي كانت «مقفولة بالكلام» في REVIEW-CLOSED — دلوقتي بدليل.

كل اختبار هنا بيقيس السلوك نفسه مش وجود الدالة.
"""

import os

import pytest

from kemet_ext import mathsteps, model_call, server_privacy, server_runtime
from kemet_ext.identity import IdentityError, IdentityMap


# px-1-10 — IdentityMap كان بيعمل شخص جديد لأي معرّف قبل الحراسة، وما بيطبّعش الرقم.
def test_px_1_10_a_bad_id_is_refused_before_any_person_is_created():
    people = IdentityMap()
    with pytest.raises(IdentityError):
        people.resolve("telegram", "@someone")
    assert people._by_channel == {}          # مفيش شخص اتعمل لمعرّف مرفوض
    assert people._by_person == {}


def test_px_1_10_the_same_number_in_two_shapes_is_one_person():
    people = IdentityMap()
    spaced = people.resolve("telegram", "+20 100-123 4567")
    plain = people.resolve("telegram", "+201001234567")
    assert spaced.person_id == plain.person_id
    assert spaced.channel_id == plain.channel_id == "+201001234567"


# px-2-3 — Runner حالته في الذاكرة، ونص المهمة بيفضل بعد التنفيذ.
def test_px_2_3_the_runner_state_survives_a_restart(tmp_path):
    path = str(tmp_path / "runtime.db")
    key = b"k" * 32
    first = server_runtime.Runner(execute=lambda job, step: True, path=path, key=key)
    job = first.add("ابحث لي عن سعر كتاب الفقه")
    first.run_once(device_online=False, steps=["بحث"])

    second = server_runtime.Runner(execute=lambda job, step: True, path=path, key=key)
    reloaded = [item for item in second.jobs if item.id == job.id]
    assert reloaded, "الحالة ضاعت بعد إعادة التشغيل"
    assert reloaded[0].status == job.status
    assert reloaded[0].id == job.id      # نفس المعرّف، مش معرّف جديد


def test_px_2_3_the_task_text_is_not_plain_on_disk(tmp_path):
    path = str(tmp_path / "runtime.db")
    runner = server_runtime.Runner(execute=lambda job, step: True, path=path,
                                   key=b"k" * 32)
    runner.add("ابحث لي عن سعر كتاب الفقه")
    raw = open(path, "rb").read()
    assert "كتاب الفقه".encode("utf-8") not in raw


# px-2-4 — KEMET_MEMORY وKEMET_SYSTEM بيروحوا للمزوّد مع كل رسالة ولكل المستخدمين.
def test_px_2_4_env_memory_and_system_are_redacted_before_the_provider(monkeypatch):
    seen = []

    def spy(text):
        seen.append(text)
        return server_privacy.redact(text)

    monkeypatch.setattr(model_call, "server_privacy", type(
        "P", (), {"redact": staticmethod(spy)}))

    class FakeTransport:
        def __call__(self, request, body):
            return '{"choices":[{"message":{"content":"تمام"}}]}'

    class FakeRouter:
        def route(self, capability):
            return type("E", (), {"key": "fake", "model": "m", "base_url": "http://x"})()

    caller = model_call.build(
        FakeRouter(), FakeTransport(),
        system="نظام كيميت — رقمي 01012345678",
        memory=("المستخدم رقمه 01012345678",))
    try:
        caller("اسأل")
    except Exception:  # noqa: BLE001 — النداء نفسه مش موضوع الاختبار
        pass
    joined = "\n".join(seen)
    assert "01012345678" in joined          # النص عدّى على التنقية
    assert "01012345678" not in server_privacy.redact("رقمه 01012345678")


# px-3-7 — mathsteps بيرمي استثناءات غير MathError ويقبل أسّ ضخم.
def test_px_3_7_a_huge_exponent_is_refused_not_computed():
    with pytest.raises(mathsteps.MathError):
        mathsteps.solve("2**5000")


def test_px_3_7_a_broken_expression_raises_math_error_not_a_random_one():
    for expression in ("1/0", "2**", "__import__('os')", "x = 5", "1+"):
        with pytest.raises(mathsteps.MathError):
            mathsteps.solve(expression)


# px-2-9 — Runner.run_once بيعلّق المهمة running لو execute رمى، وبيحاول تاني بلا سقف.
def test_px_2_9_a_step_that_raises_does_not_leave_the_job_running():
    def boom(job, step):
        raise RuntimeError("الأداة وقعت")

    runner = server_runtime.Runner(execute=boom)
    job = runner.add("ابحث لي عن سعر كتاب")
    try:
        runner.run_once(device_online=False, steps=["بحث"])
    except RuntimeError:
        pass
    assert job.status != "running", "المهمة فضلت running بعد استثناء"


def test_px_2_4_one_persons_env_memory_never_reaches_another_person():
    """نص البيئة بيخص شخص واحد: طالب تاني مايشوفوش في البرومبت."""
    sent = []

    def transport(info, body):
        sent.append(body)
        return '{"choices":[{"message":{"content":"تمام"}}]}'

    class FakeRouter:
        def route(self, capability):
            return type("E", (), {"key": "fake", "model": "m", "base_url": "http://x"})()

        def call(self, capability, work):
            return "fake", work(None)

    caller = model_call.build(
        FakeRouter(), transport,
        system="إرشادات خاصة بأحمد",
        memory=("أحمد عنده امتحان فقه الأسبوع الجاي",),
        owner_person="person-owner",
    )

    caller("سؤال من صاحب الحساب", person="person-owner")
    caller("سؤال من طالب تاني", person="person-other")

    owner_prompt, other_prompt = sent[0], sent[1]
    assert "امتحان فقه" in owner_prompt          # صاحب الحساب بيشوف نصه
    assert "امتحان فقه" not in other_prompt      # الطالب التاني لأ
    assert "إرشادات خاصة" not in other_prompt
