"""A figure that cannot be that product's price is refused, not quoted."""

from types import SimpleNamespace

from app.brain.drafting import _category_floor, _quote_is_about_the_asked_product


def test_a_phone_cannot_cost_less_than_its_floor():
    source = SimpleNamespace(sentence="Galaxy A55 بسعر 2,779 جنيه",
                             url="https://shop.example/samsung-galaxy-a55.html")
    assert _quote_is_about_the_asked_product(
        source, "سعر موبايل Samsung Galaxy A55 النهاردة؟") is False


def test_a_monitor_and_a_workstation_laptop_have_floors():
    assert _category_floor("سعر شاشة Dell UltraSharp 27") >= 1
    assert _category_floor("سعر Lenovo ThinkPad T14 النهاردة؟") >= 1


def test_a_plausible_phone_price_still_passes():
    source = SimpleNamespace(sentence="Galaxy A55 بسعر 18,999 جنيه",
                             url="https://shop.example/samsung-galaxy-a55.html")
    assert _quote_is_about_the_asked_product(
        source, "سعر موبايل Samsung Galaxy A55 النهاردة؟") is True
