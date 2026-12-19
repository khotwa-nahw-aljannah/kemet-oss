from kemet_ext import social_support as S


def test_values_compass():
    assert S.values_compass(["الأمانة"])["ok"] is True
    assert S.values_compass([])["ok"] is False


def test_positive_log():
    out = S.positive_log([{"what": "ساعدت زميلي", "date": "2026-12-14"}])
    assert len(out["entries"]) == 1


def test_retry_plan_requires_adjustment():
    out = S.retry_plan("فشلت في المسألة")
    assert out["plan"] is None
    assert S.retry_plan("فشلت", ["أبدأ بالمعطيات"])["ok"] is True


def test_encouragement_sources():
    assert S.encouragement_sources(["أمي"])["ok"] is True


def test_result_acceptance_next_step():
    out = S.result_acceptance("درجة متوسطة")
    assert out["next"] == "خطوة صغيرة واحدة"
    assert "حكم" in out["rule"]


def test_social_boundaries():
    assert S.social_boundaries(["مش بمشي واجباتي لغيري"])["ok"] is True


def test_ask_friend_needs_specific_ask():
    assert "message" not in S.ask_friend("تعبان")
    assert S.ask_friend("تعبان", "تسمعني ٥ دقايق")["ok"] is True


def test_gratitude_log_requires_specific_entries():
    assert S.gratitude_log(["شكرًا"])["ok"] is False
    out = S.gratitude_log(["شكرًا لأن أخويا ساعدني في المراجعة"])
    assert out["count"] == 1


def test_criticism_separates_abuse():
    assert S.criticism_handling("شرحك فاشل")["kind"] == "إساءة"
    assert S.criticism_handling("لو رتبت النقاط هيبقى أفضل")["kind"] == "نقد مفيد"


def test_interests_balance_share():
    out = S.interests_balance([{"name": "رسم", "hours": 3}, {"name": "قراءة", "hours": 1}])
    assert out["top_share"] == 75


def test_friend_conflict_steps():
    out = S.friend_conflict("خلاف على مشروع")
    assert len(out["steps"]) == 3


def test_realistic_trust():
    assert S.realistic_trust([])["trust"] == "غير محدد"
    assert S.realistic_trust(["وفى بوعده"])["trust"] == "مبنية على أدلة"


def test_social_comparison_reframes():
    out = S.social_comparison("بص لدرجات زمايلي")
    assert "بنفسك" in out["reframe"] and "مفيش مقارنة" in out["rule"]


def test_change_day_defers_last():
    out = S.change_day(["امتحان", "نقل مدرسة", "مكالمة"])
    assert out["defer"] == "مكالمة"


def test_support_phrases_known_context():
    assert len(S.support_phrases("قلق")["phrases"]) == 2
    assert S.support_phrases("طقس")["ok"] is False


def test_interest_recovery_plan():
    out = S.interest_recovery(["الرسم"])
    assert out["plan"][0].startswith("١٠ دقايق")


def test_teacher_thanks():
    out = S.teacher_thanks("أحمد", "شرحك للقاعدة")
    assert "أحمد" in out["message"]


def test_rumor_handling_normal():
    out = S.rumor_handling("فيه كلام في الفصل")
    assert out["escalate"] is False and len(out["steps"]) == 3


def test_rumor_handling_escalates_on_risk():
    out = S.rumor_handling("مش عايز أعيش بسبب الكلام")
    assert out["escalate"] is True


def test_personal_decision_needs_two_options():
    assert S.personal_decision(["خيار"])["ok"] is False
    assert S.personal_decision(["أ", "ب"], ["الأمانة"])["ok"] is True


def test_trusted_talk_escalates():
    out = S.trusted_talk("أمي", "أذي نفسي")
    assert out["escalate"] is True and "حالًا" in out["message"]
    out2 = S.trusted_talk("أمي", "متضايق من الدرجة")
    assert out2["escalate"] is False and out2["opening"]
