"""Batch 41, through the whole reply path (no import of the new module, so it
runs, and fails, against the tree before this batch).

Evidence note: scripted model, search stubbed to return nothing.
"""

import pytest

from app import web_search
from app.brain import claim_ledger, grounding
from app.brain.drafting import BrainService
from tests.test_brain_drafting import ScriptedClient, brain_settings
from tests.test_round_thirty_evidence import _reply, db_session, identities  # noqa: F401
from tests.test_integration_outbox_flow import seed_connector
from tests.test_brain_drafting import account_for

NOTE = claim_ledger.GENERAL_KNOWLEDGE_NOTE


async def _ask(db_session, identities, monkeypatch, question, answer):  # noqa: F811
    await seed_connector(db_session, identities)

    async def fake_search(query, **_kwargs):
        return web_search.SearchOutcome("ok", [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)
    client = ScriptedClient(answer, answer, answer)
    service = BrainService(db_session, settings=brain_settings(), client=client)
    return await _reply(service, identities, question, "G")


async def test_a_reply_is_never_the_note_alone(db_session, identities, monkeypatch):
    reply = await _ask(
        db_session, identities, monkeypatch,
        "ايه الشركات اللي بتوظف خريجين؟",
        "أمازون بتوظف من غير شهاده وبتدفع مية الف جنيه.",
    )
    assert reply.strip() != NOTE
    assert not reply.strip().startswith(NOTE)
    # الرد مابيقولش إنه بحث لو مابحثش: بعد ١٩ ديسمبر ٢٠٢٦ التيرن اللي مابحثش
    # بيرد بسؤال توضيحي بدل «دورت وملقيتش». الاتنين صادقين، والمهم إن الرد
    # ماهواش الوسم لوحده.
    assert reply.strip() in (
        grounding.HONEST_UNCERTAIN,
        grounding.NO_SEARCH_ASK_MORE,
    ), reply


@pytest.mark.parametrize(
    "question,answer",
    [
        ("امتى النتيجة؟", "النتيجة هتطلع بعد تلات ايام."),
        ("ايه المطلوب في الامتحان؟", "الدرجة النهائية مية."),
        ("اقرا انهي صفحة؟", "الرقم اللي في الصفحة عشرين."),
        ("ايه الجديد في الخطة؟", "الباقة فيها مية وعشرين."),
    ],
)
async def test_a_figure_a_student_could_act_on_is_cut_not_labelled(
    db_session, identities, monkeypatch, question, answer
):
    reply = await _ask(db_session, identities, monkeypatch, question, answer)
    assert NOTE not in reply, reply


@pytest.mark.parametrize(
    "question,answer",
    [
        ("ايه معلومات عن مصر؟", "مصر بلد كبير وفيها تسعين مليون."),
        ("ايه خطوات المذاكرة؟", "في تلات حاجات لازم تعملها: نظم وقتك وراجع وحل."),
    ],
)
async def test_background_figures_keep_the_answer(
    db_session, identities, monkeypatch, question, answer
):
    reply = await _ask(db_session, identities, monkeypatch, question, answer)
    assert reply.startswith(answer), reply
    assert grounding.HONEST_UNCERTAIN not in reply
    assert reply in (answer, f"{answer} {NOTE}"), reply


async def test_a_bare_count_on_a_counted_noun_is_background_and_labelled(
    db_session, identities, monkeypatch
):
    """Batch 42: the reader's tier decides, not the old adjacency rule, so a
    count of people is background and goes out with the note."""
    answer = "مصر فيها تسعين مليون نسمة."
    reply = await _ask(
        db_session, identities, monkeypatch, "ايه معلومات عن مصر؟", answer,
    )
    assert reply == f"{answer} {NOTE}", reply


async def test_a_named_product_with_a_bare_count_is_general_knowledge(
    db_session, identities, monkeypatch
):
    answer = "نتفليكس عندها تلاتين مليون."
    reply = await _ask(
        db_session, identities, monkeypatch, "ايه نتفليكس؟", answer
    )
    assert reply == f"{answer} {NOTE}", reply


@pytest.mark.parametrize(
    "question,answer",
    [
        # a price with a product name stays cut
        ("ايه نتفليكس؟", "نتفليكس بتاخد خمسين جنيه."),
        ("ايه نتفليكس؟", "اشتراك نتفليكس بتلاتين."),
        # a date with a product name stays cut
        ("ايه نتفليكس؟", "نتفليكس اتأسست سنة الفين وسبعة."),
        # an offer feature with a product name stays cut
        ("ايه نتفليكس؟", "نتفليكس فيها تلاتين قناة."),
        ("ايه نتفليكس؟", "نتفليكس بتشتغل على تلات اجهزه."),
        # سؤال سعر صريح: رقم المنتج لازم مصدر أو سطر صادق (قرار الوالد ١٩ ديسمبر)
        ("نتفليكس بكام في مصر؟", "نتفليكس بتاخد خمسين جنيه في الشهر."),
    ],
)
async def test_a_product_with_a_price_a_date_or_an_offer_stays_strict(
    db_session, identities, monkeypatch, question, answer
):
    reply = await _ask(db_session, identities, monkeypatch, question, answer)
    assert NOTE not in reply, reply


@pytest.mark.parametrize(
    "question,answer",
    [
        # a question that asks for the count is a count question: strict
        ("نتفليكس عندها كام؟", "نتفليكس عندها تلاتين مليون مشترك."),
        # the dual reader stays strict
        ("ايه نصيحتك للمذاكرة؟", "ذاكر ساعتين وخد راحة خمس دقايق."),
    ],
)
async def test_known_limit_a_count_question_and_a_dual_stay_cut(
    db_session, identities, monkeypatch, question, answer
):
    """The count question is strict on purpose. The dual («ساعتين») is read by
    the dual reader, which stays strict and is the one piece of the old
    reader kept on this path. RECORDED, NOT INTENDED: cutting study advice
    over a dual is unhelpful and is on the list to revisit."""
    reply = await _ask(db_session, identities, monkeypatch, question, answer)
    assert NOTE not in reply, reply


ANSWER = "السرعة هي معدل تغير المكان."


@pytest.mark.parametrize(
    "shape",
    [
        "{n} {a}",
        "{a} {n} {a}",
        "{a} {n} {n}",
        "{n} {n}",
        "{n}",
        "{n}\n{n}",
    ],
)
def test_the_note_is_never_left_as_the_answer_wherever_it_sits(shape):
    """The note can be at the start, in the middle, twice, or all there is.
    Detach then a later cut then attach, in the shipping order, must never
    give back the note on its own or more than one copy."""
    reply = shape.format(n=NOTE, a=ANSWER)
    bare, labelled = claim_ledger.detach_general_note(reply)
    assert NOTE not in bare
    # a later stage that cuts the answer away entirely
    for later in (bare, "", "   "):
        final = claim_ledger.attach_general_note(later, labelled)
        assert final.strip() != NOTE
        assert final.count(NOTE) <= 1
        assert not final.strip().startswith(NOTE)
        if ANSWER not in later:
            assert NOTE not in final
    # and a reply that still carries a note of its own at the final return
    for raw in (reply, f"{NOTE} {NOTE}", NOTE, f"x {NOTE} y {NOTE}"):
        final = claim_ledger.attach_general_note(raw, labelled)
        assert final.count(NOTE) <= 1
        assert final.strip() != NOTE
    if ANSWER not in reply:
        assert bare == grounding.HONEST_UNCERTAIN
        assert claim_ledger.attach_general_note(reply, None) == grounding.HONEST_UNCERTAIN


TWO = "السرعة هي معدل تغير المكان. وهي بتتقاس بالمتر في الثانية."


def test_the_label_follows_the_claim_and_nothing_at_all_is_never_a_reply():
    """One rule. A cut to empty lands on the nothing-found line, with or
    without a note ever having been there. A partial cut keeps the label.
    A remainder under three words is the nothing-found line."""
    _, labelled = claim_ledger.detach_general_note(f"{TWO} {NOTE}")
    for empty in ("", "  ", "\n", NOTE, f"{NOTE} {NOTE}"):
        assert claim_ledger.attach_general_note(empty, labelled) == grounding.HONEST_UNCERTAIN
        assert claim_ledger.attach_general_note(empty, None) == grounding.HONEST_UNCERTAIN
    kept = claim_ledger.attach_general_note("السرعة هي معدل تغير المكان.", labelled)
    assert kept == f"السرعة هي معدل تغير المكان. {NOTE}"
    assert claim_ledger.attach_general_note("السرعة هي", labelled) == grounding.HONEST_UNCERTAIN
    assert claim_ledger.attach_general_note("كلام تاني خالص هنا.", labelled) == "كلام تاني خالص هنا."


@pytest.mark.parametrize(
    "shape",
    ["{n} {a}", "{a} {n} {b}", "{a} {n} {a}", "{a}\n{n}\n{b}", "{a} {b} {n}", "{n} {n} {a} {b}"],
)
@pytest.mark.parametrize("cut", ["none", "all", "one_of_two", "prefix_spacing"])
def test_detach_cut_attach_walk(shape, cut):
    """Shipping order: detach, a real later cut, attach."""
    a, b = "السرعة هي معدل تغير المكان.", "وهي بتتقاس بالمتر في الثانية."
    raw = shape.format(n=NOTE, a=a, b=b)
    bare, labelled = claim_ledger.detach_general_note(raw)
    if cut == "none":
        later = bare
    elif cut == "all":
        later = ""
    elif cut == "one_of_two":
        later = bare.replace(b, "")
    else:
        later = "  السرعة   هي معدل\nتغير المكان.  "
    final = claim_ledger.attach_general_note(later, labelled)
    assert final.strip()
    assert final.count(NOTE) <= 1 and final.strip() != NOTE
    if cut == "all":
        assert final == grounding.HONEST_UNCERTAIN
    elif b in bare and a in bare and cut in ("one_of_two", "prefix_spacing"):
        assert final.endswith(NOTE)
    elif cut == "none":
        assert final.endswith(NOTE)


def test_a_fragment_of_a_punctuated_answer_is_the_nothing_found_line():
    """Batch 42. The labelled answer ends in a full stop and what a cut left
    does not: the end was taken off, so it is not an answer."""
    full = "السرعة هي معدل تغير المكان بالنسبة للزمن."
    _, labelled = claim_ledger.detach_general_note(f"{full} {NOTE}")
    assert (
        claim_ledger.attach_general_note("السرعة هي معدل تغير", labelled)
        == grounding.HONEST_UNCERTAIN
    )
    assert claim_ledger.attach_general_note(full, labelled) == f"{full} {NOTE}"


def test_an_answer_with_no_final_punctuation_is_not_judged_a_fragment():
    full = "السرعة هي معدل تغير المكان بالنسبة للزمن"
    _, labelled = claim_ledger.detach_general_note(f"{full} {NOTE}")
    assert claim_ledger.attach_general_note(full, labelled) == f"{full} {NOTE}"
    assert (
        claim_ledger.attach_general_note("السرعة هي معدل تغير", labelled)
        == "السرعة هي معدل تغير " + NOTE
    )


@pytest.mark.parametrize(
    "question,answer",
    [
        ("ايه السرعة؟", "السرعة هي معدل تغير المكان بالنسبة للزمن."),
        ("ايه نصايح المذاكرة؟", "- ذاكر شوية كل يوم\n- ارتاح بين كل حصتين\n- نام كويس بالليل."),
        ("ايه نصيحتك؟", "ذاكر شوية كل يوم وارتاح بعدها كويس 👍"),
        ("ايه السرعة؟", "السرعة هي معدل تغير المكان بالنسبة للزمن"),
    ],
)
async def test_the_delivered_text_is_what_attach_returned_byte_for_byte(
    db_session, identities, monkeypatch, question, answer  # noqa: F811
):
    """The real path, to the outbox: nothing between the draft and the outbox
    may touch the text after attach_general_note. A stage that stripped a
    trailing full stop would turn a good answer into a fragment, so the reply
    returned to the caller and the text stored for delivery must both be
    exactly what attach returned last."""
    from sqlalchemy import text as sql

    returned: list[str] = []
    real = claim_ledger.attach_general_note

    def spy(reply, bare):
        out = real(reply, bare)
        returned.append(out)
        return out

    monkeypatch.setattr(claim_ledger, "attach_general_note", spy)
    await seed_connector(db_session, identities)

    async def fake_search(query, **_kwargs):
        return web_search.SearchOutcome("ok", [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)
    service = BrainService(
        db_session, settings=brain_settings(), client=ScriptedClient(answer, answer, answer)
    )
    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text=question,
        provider_message_id="wamid.B42IDENT",
    )
    assert returned, "the final return no longer goes through attach_general_note"
    stored = (
        await db_session.execute(
            sql(
                "SELECT payload ->> 'text' FROM public.kemet_connector_outbox "
                "WHERE owner_id = :o"
            ),
            {"o": identities["owner_id"]},
        )
    ).scalar_one()
    assert result["reply"] == returned[-1], (result["reply"], returned[-1])
    assert stored == returned[-1], (stored, returned[-1])


def test_drafting_returns_attach_as_its_last_statement():
    import ast
    import pathlib

    import app.brain.drafting as drafting

    tree = ast.parse(pathlib.Path(drafting.__file__).read_text(encoding="utf-8"))
    hosts = [
        fn for fn in ast.walk(tree)
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
        and any(
            isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "attach_general_note"
            for n in ast.walk(fn)
        )
    ]
    assert len(hosts) == 1
    last = hosts[0].body[-1]
    assert isinstance(last, ast.Return)
    assert getattr(last.value.func, "attr", "") == "attach_general_note"
    calls = [
        n for n in ast.walk(hosts[0])
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "attach_general_note"
    ]
    assert len(calls) == 1


def test_a_reply_in_several_lines_is_judged_by_its_own_last_line():
    lines = "• اول نقطة مهمة\n• تاني نقطة مهمة."
    _, labelled = claim_ledger.detach_general_note(f"{lines} {NOTE}")
    assert (
        claim_ledger.attach_general_note("• اول نقطة مهمة", labelled)
        == grounding.HONEST_UNCERTAIN
    )
    assert claim_ledger.attach_general_note("• تاني نقطة مهمة.", labelled) == (
        "• تاني نقطة مهمة. " + NOTE
    )


def test_a_reply_ending_in_an_emoji_is_not_judged_a_fragment():
    one = "ذاكر شوية كل يوم. وارتاح بعدها كويس."
    _, labelled = claim_ledger.detach_general_note(f"{one} {NOTE}")
    assert claim_ledger.attach_general_note("ذاكر شوية كل يوم.", labelled) == (
        "ذاكر شوية كل يوم. " + NOTE
    )
    emoji = "ذاكر شوية كل يوم 👍"
    _, labelled = claim_ledger.detach_general_note(f"{emoji} {NOTE}")
    assert claim_ledger.attach_general_note(emoji, labelled) == f"{emoji} {NOTE}"

async def test_a_product_question_with_no_figure_is_labelled_not_cut(
    db_session, identities, monkeypatch
):
    """قرار الوالد ١٩ ديسمبر ٢٠٢٦: الإجابة العامة مسموحة وموسومة طول ما مفيش
    رقم ولا سعر ولا تاريخ ولا عرض. «ينفع أستخدم نتفليكس؟» سؤال مفيهوش رقم،
    فالإجابة العامة الموسومة هي الرد الصح — القطع كان بيخلّي كل سؤال منتج
    يتقفل حتى لو مش بيطلب حقيقة متغيّرة."""
    answer = "أيوه ينفع، نتفليكس بيشتغل على الموبايل."
    reply = await _ask(
        db_session, identities, monkeypatch, "ينفع استخدم نتفليكس؟", answer
    )
    assert reply == f"{answer} {NOTE}", reply


async def test_a_price_question_does_not_get_the_general_answer(
    db_session, identities, monkeypatch
):
    """ونفس السؤال أول ما يدخل سعر: الرقم مايخرجش من غير مصدر."""
    answer = "نتفليكس بتاخد خمسين جنيه في الشهر."
    reply = await _ask(
        db_session, identities, monkeypatch, "نتفليكس بكام في مصر؟", answer
    )
    assert "خمسين" not in reply, reply
    assert NOTE not in reply, reply
