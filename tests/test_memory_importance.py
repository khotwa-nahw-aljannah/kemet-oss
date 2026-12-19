"""تقييم أهمية الذكرى قبل تخزينها (فكرة MetaGPT، MIT)."""

import asyncio

from app.brain import memory_importance


class _FakeClient:
    def __init__(self, answer):
        self.answer = answer
        self.calls = 0

    async def complete(self, messages):
        self.calls += 1
        return self.answer


class _BrokenClient:
    async def complete(self, messages):
        raise RuntimeError("provider down")


def test_one_call_rates_the_whole_batch():
    # نداء واحد لكل حقائق التيرن، مش نداء لكل حقيقة
    client = _FakeClient("9\n2\n")
    scores = asyncio.run(memory_importance.score(client, ["بحب القهوة", "النكتة دي حلوة"]))
    assert scores == [9, 2]
    assert client.calls == 1


def test_a_trivial_fact_is_dropped_and_an_important_one_kept():
    assert memory_importance.keep(2) is False
    assert memory_importance.keep(9) is True


def test_an_unrated_fact_is_kept_not_lost():
    # لو التقييم فشل، الحقيقة بتتحفظ — ما نضيّعش ذكرى عشان مزوّد وقع
    scores = asyncio.run(memory_importance.score(_BrokenClient(), ["اسمي أحمد"]))
    assert scores == [None]
    assert memory_importance.keep(None) is True


def test_scores_are_read_in_order_and_padded():
    # القراءة بترتيب السطور، والناقص بيتكمّل None
    assert memory_importance.parse_scores("10\nكلام\n4", 3) == [10, 4, None]
    assert memory_importance.parse_scores("", 2) == [None, None]


def test_the_extraction_path_rates_before_storing():
    # التوصيل نفسه: الاستخراج بيسأل عن الأهمية قبل الكتابة، ويسجّلها مع الذكرى
    import inspect

    from app.brain import drafting

    source = inspect.getsource(drafting.BrainService._extract_facts)
    assert "memory_importance.score(" in source
    assert "memory_importance.keep(" in source
    assert '"importance": importance' in source
