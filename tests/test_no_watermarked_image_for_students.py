"""صورة بعلامة مائية مش تتبعت لطالب (قرار الوالد، ١٩ ديسمبر ٢٠٢٦)."""

from app import image_gen


class _Settings:
    def __init__(self, **kw):
        for key, value in kw.items():
            setattr(self, key, value)


def test_pollinations_is_not_in_the_chain_by_default():
    chain = image_gen.providers(_Settings(image_provider="auto"))
    assert "pollinations" not in chain


def test_pollinations_comes_back_only_when_the_owner_allows_the_mark():
    chain = image_gen.providers(
        _Settings(image_provider="auto", image_allow_watermark="on"))
    assert "pollinations" in chain


def test_an_explicit_choice_of_pollinations_is_still_honoured():
    chain = image_gen.providers(_Settings(image_provider="pollinations"))
    assert chain == ["pollinations"]


def test_status_says_which_providers_can_serve_now():
    state = image_gen.status(_Settings(image_provider="auto"))
    assert isinstance(state["providers"], list)
    assert "watermark" in str(state["free_limits"])
