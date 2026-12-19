"""The no-source line is for live facts, not for ordinary answers."""

import asyncio

from app import web_search
from app.brain import claim_ledger, grounding


class _Result:
    def mappings(self):
        return self

    def first(self):
        return None

    def all(self):
        return []

    def scalar_one(self):
        return None


class _Session:
    async def execute(self, *args, **kwargs):
        return _Result()

    async def commit(self):
        return None


QUESTION = "ايه الفرق بين who و whom؟"
ANSWER = "who للفاعل و whom للمفعول به، والفرق إن whom بعد حرف جر."


def _settle(general_ok):
    return asyncio.run(claim_ledger.settle(
        _Session(), owner_id="o", turn_id="t", surface="app",
        reply=ANSWER, accepted=(), question=QUESTION, evidence=(),
        general_ok=general_ok,
    ))


def test_the_question_itself_needs_no_search():
    assert web_search.needs_search(QUESTION) is False


def test_with_general_ok_the_answer_survives_with_the_note():
    reply = _settle(True)
    assert "whom" in reply
    assert reply.startswith(ANSWER)


def test_without_general_ok_the_strict_rule_still_refuses():
    reply = _settle(False)
    assert reply.strip().startswith(grounding.HONEST_UNCERTAIN)


def test_a_price_question_never_gets_general_ok():
    assert web_search.needs_search("سعر الدولار النهاردة كام؟") is True
