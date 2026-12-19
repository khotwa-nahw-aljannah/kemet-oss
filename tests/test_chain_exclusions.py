"""A provider that answers every request with a 400 is out of the chain, not in it.

١٩ ديسمبر ٢٠٢٦: pollinations بترد HTTP 400 على كل موديل («Invalid model or
alias: openai/gpt-6-luna:classic»)، وكانت لسه في السلسلة بتاكل وقت كل سؤال.
"""

from app import model_registry


def test_pollinations_is_out_of_the_chat_chain():
    assert "pollinations" not in [entry.key for entry in model_registry.usable()]


def test_pollinations_is_still_registered_and_measurable():
    """برّه السلسلة مش برّه السجل: /brain-probe لازم يفضل يقدر يقيسه."""
    assert "pollinations" in [entry.key for entry in model_registry.ENTRIES]


def test_every_exclusion_carries_a_dated_reason():
    assert model_registry.CHAIN_EXCLUDED
    for key, reason in model_registry.CHAIN_EXCLUDED.items():
        assert key, "مفتاح فاضي"
        assert "٢٠٢٦" in reason, key
        assert "الرجوع بكوميد واحد" in reason or "الرجوع بكوميت واحد" in reason, key


def test_the_chain_is_not_empty_after_the_exclusion():
    assert [entry.key for entry in model_registry.usable()]
