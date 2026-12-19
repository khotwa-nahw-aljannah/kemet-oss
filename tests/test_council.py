"""The council keeps the answer most providers agree on, and says so when none do."""

from __future__ import annotations

from app.brain.council import Candidate, deliberate, needs_council, normalise


def test_two_providers_agreeing_beat_one_dissenting():
    verdict = deliberate(
        [
            Candidate("groq", "الجواب ٤٢"),
            Candidate("gemini", "الجواب ٤٢"),
            Candidate("openrouter", "الجواب ٤٣"),
        ]
    )
    assert verdict.text == "الجواب ٤٢"
    assert verdict.agreement == 2
    assert verdict.total == 3
    assert verdict.method == "majority"
    assert verdict.dissent == ("openrouter",)


def test_everyone_agreeing_is_unanimous():
    verdict = deliberate([Candidate("a", "نعم"), Candidate("b", "نعم")])
    assert verdict.method == "unanimous"
    assert verdict.dissent == ()


def test_formatting_differences_are_not_disagreement():
    verdict = deliberate(
        [
            Candidate("a", "إجابةٌ صحيحة!"),
            Candidate("b", "اجابه صحيحه"),
            Candidate("c", "  إجابة   صحيحة  "),
        ]
    )
    assert verdict.agreement == 3
    assert verdict.method == "unanimous"


def test_a_tie_follows_the_preferred_provider():
    candidates = [Candidate("slow", "أ"), Candidate("fast", "ب")]
    first = deliberate(candidates, quorum=1, prefer=("fast", "slow"))
    second = deliberate(candidates, quorum=1, prefer=("slow", "fast"))
    assert first.text == "ب"
    assert second.text == "أ"


def test_one_answer_alone_is_kept():
    verdict = deliberate([Candidate("a", "واحد"), Candidate("b", error="timeout")])
    assert verdict.text == "واحد"
    assert verdict.total == 1


def test_no_answers_is_a_verdict_not_an_exception():
    verdict = deliberate(
        [Candidate("a", error="429"), Candidate("b", error="500")]
    )
    assert verdict.text is None
    assert verdict.answered is False
    assert verdict.note == "no_answers"


def test_no_candidates_at_all():
    verdict = deliberate([])
    assert verdict.text is None
    assert verdict.note == "no_candidates"
    assert deliberate(None).note == "no_candidates"


def test_a_split_without_quorum_declines_to_answer():
    verdict = deliberate(
        [Candidate("a", "أ"), Candidate("b", "ب"), Candidate("c", "ج")], quorum=2
    )
    assert verdict.text is None
    assert verdict.note == "no_quorum"
    assert verdict.method == "split"
    assert len(verdict.dissent) == 2
    assert "a" not in verdict.dissent


def test_blank_answers_are_not_candidates():
    verdict = deliberate([Candidate("a", "   "), Candidate("b", "حقيقي")])
    assert verdict.text == "حقيقي"
    assert verdict.total == 1


def test_plain_dicts_are_accepted():
    verdict = deliberate([{"provider": "a", "text": "نفس"}, {"provider": "b", "text": "نفس"}])
    assert verdict.agreement == 2


def test_unknown_shapes_are_ignored():
    verdict = deliberate([42, None, Candidate("a", "جواب")])
    assert verdict.text == "جواب"


def test_normalise_folds_the_common_arabic_variants():
    assert normalise("أَحْمَد") == normalise("احمد")
    assert normalise("مدرسة") == normalise("مدرسه")
    assert normalise("  كلمتان  ") == "كلمتان"


# --- the council stays optional -------------------------------------------


def test_an_ordinary_question_is_answered_by_one_provider():
    assert needs_council("ازاي ألخص درس التاريخ؟").needed is False
    assert needs_council("").needed is False


def test_an_explicit_request_always_uses_the_council():
    assert needs_council("أي حاجة", explicit=True).reason == "explicit"
    assert needs_council("/council هل ده صح؟").reason == "explicit"


def test_asking_for_a_second_opinion_counts():
    assert needs_council("متأكد من الرقم ده؟").needed is True
    assert needs_council("عايز رأي تاني في الموضوع").reason == "asked_for_it"


def test_a_question_with_several_parts_uses_the_council():
    assert needs_council("أشرح إيه الأول؟ وإمتى أبدأ؟ وإزاي أقيس؟").reason == "multi_part"


def test_high_stakes_topics_use_the_council():
    assert needs_council("الجرعة دي صح لبنت عندها ٩ سنين؟").reason == "high_stakes"
    assert needs_council("المحضر ده عليه غرامة؟").reason == "high_stakes"


def test_a_long_question_uses_the_council():
    assert needs_council("ا" * 400).reason == "long"
