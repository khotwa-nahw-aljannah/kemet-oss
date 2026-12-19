"""Batch 49: the extraction call is skipped only for a question about the app.

42i skipped the extraction call for any question that said nothing about him,
which spent the call where it was not needed but also risked reading a fact as
a question. The rule is now the narrow one: the call is skipped only when the
message asks about the service itself, and every other message keeps it.

One message in his history is deliberately left out: a voice note about how
KEMET should quote a verse is not about the service, so it keeps its call.
Adding آية or قرآن to the service list would also skip the call for a real
question about a verse, and that is the unsafe direction.
"""

import pytest

from app import web_search
from app.brain import drafting as drafting_module
from app.brain.drafting import BrainService

from tests.test_brain_drafting import (
    ScriptedClient,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector
from tests.test_round_thirty_evidence import _reply


DRAFT = "أيوه، الباقة بتتجدد لوحدها كل شهر."

# Real messages about the app: these skip the extraction call.
SERVICE_QUESTIONS = (
    "الصوت وصلني يسطا بس مش واضح وقصير قوي 😅 ممكن تعيده؟",
    "وصلني يسطا: حل الباب 3 الدرس 1 (الاتزان الكيميائي) من كتاب الطيب مع فيديو "
    "الشرح 🧪 تحب أعمل إيه فيه؟ أضيفه كمهمة في TickTick، ولا أطلعلك ملخص للدرس، "
    "ولا بس تحفظه عندك للواجب؟",
    "مش واضح إيه يسطا؟ 🙏 لو قصدك الـ PDF بتاع السبورة: خط اليد صغير على الخلفية "
    "الغامقة، أعملهولك بخلفية بيضا وكتابة أغمق وأكبر؟",
    "[voice note] تذكير بصلاة الجماعة ده تخلي فيه أوبشن لو هو ذكر تذكير بصلاة "
    "الجماعة لو هو أنثى ما فيش تذكير بصلاة الجماعة عنده تمام؟",
    "[voice note] كان في تفعيل التجويد تلوين التجويد مقفول افتراضيا يعني هو كده "
    "كده مقفول ولا ممكن افعله وممكن ما افعلوش؟",
)

# Questions that carry something about him: these keep the call.
FACT_QUESTIONS = (
    "ممكن تقولي امتحاناتي في الفيزياء والكيمياء هتكون امتى؟",
    "الفيزياء صعبة عليّ قوي، أذاكرها إزاي قبل الامتحان؟",
    "بحس إني مش فاهم الكيمياء خالص، أعمل إيه؟",
    "مراتي بتشتكي من صوابع رجليها، أعملها إيه؟",
    "أبويا عنده سكر ومش عارف ياكل إيه، أعملله إيه؟",
    "أمي تعبانة ومش عارفة تنام من كام يوم، أعملها إيه؟",
    "بفكر أسافر أسكندرية الأسبوع الجاي، رأيك إيه؟",
)


async def _purposes(db_session, identities, monkeypatch, text, tag):
    await seed_connector(db_session, identities)

    async def fake_search(query, **kw):
        return web_search.SearchOutcome("ok", [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)
    client = ScriptedClient(*([DRAFT] + ["[]"] * 7))
    service = BrainService(
        db_session, settings=brain_settings(llm_extract_memory=True), client=client
    )
    await _reply(service, identities, text, tag)
    out = []
    for call in client.calls:
        head = getattr(call[0], "content", "") or ""
        out.append("extract" if "استخرج الحقائق" in head else "draft")
    return out


@pytest.mark.parametrize("text", SERVICE_QUESTIONS)
def test_a_service_question_is_recognised(text):
    assert drafting_module._asks_about_the_service(text) is True, text


@pytest.mark.parametrize("text", FACT_QUESTIONS)
def test_a_question_about_him_is_not_a_service_question(text):
    assert drafting_module._asks_about_the_service(text) is False, text


@pytest.mark.parametrize("text", SERVICE_QUESTIONS)
@pytest.mark.asyncio
async def test_a_service_question_costs_one_model_call(
    db_session, identities, monkeypatch, text
):
    purposes = await _purposes(db_session, identities, monkeypatch, text, "V")
    assert purposes == ["draft"], text


@pytest.mark.parametrize("text", FACT_QUESTIONS)
@pytest.mark.asyncio
async def test_a_question_about_him_costs_two_model_calls(
    db_session, identities, monkeypatch, text
):
    purposes = await _purposes(db_session, identities, monkeypatch, text, "F")
    assert purposes == ["draft", "extract"], text
