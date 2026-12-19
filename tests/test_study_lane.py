"""A model that failed the grammar check may not answer a study question."""

from app import model_registry


def test_the_model_that_passed_three_of_three_may_answer_study():
    assert model_registry.may_answer_study("gemini-3.5-flash-lite") is True


def test_a_model_that_failed_one_repeat_may_not():
    # قال «مفعول به» مرة من تلاتة، فمش مؤهل يشرح إعراب.
    assert model_registry.may_answer_study(
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free") is False


def test_an_unmeasured_or_failed_model_may_not():
    assert model_registry.may_answer_study("koboldcpp/Llama-3.2-3B-Instruct") is False
    assert model_registry.may_answer_study("") is False


def test_the_slow_standby_passed_three_of_three():
    assert model_registry.may_answer_study("nvidia/nemotron-3.5-lightning:free") is True
    assert model_registry.study_lane_models()[0] == "gemini-3.5-flash-lite"


def test_every_lane_model_passed_the_grammar_check():
    for row in model_registry.STUDY_LANE:
        assert "i3rab_fail" in row["passed"], row


def test_the_lane_is_reported():
    import inspect

    from app import main

    assert "study_lane" in inspect.getsource(main.health)
