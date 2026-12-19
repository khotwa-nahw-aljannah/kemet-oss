"""تلخيص المستندات الكبيرة: تغطية كاملة، ملخصات مش نص، وفشل بيتقال."""

import asyncio

from app.brain import doc_summary
from app.user_budget import prompt_tokens


def _run(coro):
    return asyncio.run(coro)


def _big_doc(paragraphs=60, sentence_chars=120):
    line = ("الماء طهور لا ينجسه شيء إلا إذا تغيّر أحد أوصافه. " * 4)[:sentence_chars]
    return "\n".join(f"الفقرة {i}: {line}" for i in range(1, paragraphs + 1))


class FakeSummariser:
    def __init__(self, fail_on=()):
        self.calls = []
        self.fail_on = set(fail_on)

    async def __call__(self, text, instruction):
        self.calls.append((len(text), instruction[:20]))
        if len(self.calls) in self.fail_on:
            raise RuntimeError("مزوّد واقع")
        return f"ملخص قصير ({len(text)} حرف)."


def test_a_small_document_is_one_part():
    assert doc_summary.split_text("سطر واحد قصير", part_chars=100) == ["سطر واحد قصير"]


def test_a_big_document_is_split_on_paragraphs_without_cutting_words():
    text = _big_doc(60)
    parts = doc_summary.split_text(text, part_chars=1000)
    assert len(parts) > 1
    joined = "".join(parts).replace("\n", "").replace(" ", "")
    assert joined == text.replace("\n", "").replace(" ", "")
    for part in parts:
        assert len(part) <= 1200


def test_the_whole_document_is_covered_not_just_the_start():
    text = _big_doc(60)
    fake = FakeSummariser()
    result = _run(doc_summary.summarise(text, fake, part_chars=1000))
    assert result["parts"] > 1
    assert result["failed"] == 0
    # المقارنة من غير أسطر: التقسيم مابيضيّعش حرف محتوى.
    assert result["chars_in"] >= len(text.replace("\n", "")) - 200


def test_the_final_call_sees_summaries_not_the_whole_document():
    text = _big_doc(60)
    fake = FakeSummariser()
    result = _run(doc_summary.summarise(text, fake, part_chars=1000))
    part_calls = fake.calls[:-1]
    final_call_chars = fake.calls[-1][0]
    assert all(size <= 1200 for size, _ in part_calls)
    assert final_call_chars < len(text) / 2


def test_a_failed_part_is_counted_and_the_rest_still_summarised():
    text = _big_doc(60)
    fake = FakeSummariser(fail_on=(2,))
    result = _run(doc_summary.summarise(text, fake, part_chars=1000))
    assert result["failed"] == 1
    assert result["summary"]


def test_every_part_failing_returns_nothing_and_says_so():
    text = _big_doc(20)
    fake = FakeSummariser(fail_on=tuple(range(1, 50)))
    result = _run(doc_summary.summarise(text, fake, part_chars=1000))
    assert result["summary"] == ""
    assert result["failed"] == result["parts"]


def test_too_many_parts_are_capped_and_flagged():
    text = _big_doc(200)
    fake = FakeSummariser()
    result = _run(doc_summary.summarise(text, fake, part_chars=500, max_parts=5))
    assert result["parts"] == 5
    assert result["doc_truncated"] is True


def test_the_user_is_told_how_the_file_was_read():
    result = {"parts": 8, "failed": 0, "chars_in": 48000, "doc_truncated": False}
    line = doc_summary.note(result, name="ملف الفقه.docx")
    assert "48,000" in line and "8 أجزاء" in line
    assert "مفيش نص أقدر ألخّصه" in doc_summary.note({"parts": 0})


def test_the_map_reduce_cuts_the_tokens_of_the_final_call():
    text = _big_doc(200)
    fake = FakeSummariser()
    result = _run(doc_summary.summarise(text, fake, part_chars=1000))
    before = prompt_tokens(text)
    after = prompt_tokens(result["summary"] or "")
    assert after < before
    assert result["chars_in"] > 12000
    assert len(fake.calls) == result["parts"] + 1


def _docx_bytes(paragraphs):
    import io
    import zipfile

    word = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = "".join(
        f"<w:p><w:r><w:t>الفقرة {i}: " + ("الماء طهور لا ينجسه شيء. " * 6) + "</w:t></w:r></w:p>"
        for i in range(1, paragraphs + 1))
    xml = (f'<?xml version="1.0"?><w:document xmlns:w="{word}">'
           f"<w:body>{body}</w:body></w:document>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return buffer.getvalue()


def test_a_big_attachment_is_summarised_instead_of_truncated(monkeypatch):
    """المسار الحقيقي: ملف كبير مرفوع → ملخص + سطر يقول للمستخدم."""
    import uuid

    from app import api as api_module

    data = _docx_bytes(200)

    class FakeStore:
        def __init__(self, *args, **kwargs):
            pass

        async def read(self, owner_id, media_id, expected_sha256=None):
            return ({"filename": "ملف الفقه.docx",
                     "mime_type": "application/vnd.openxmlformats-officedocument"
                                  ".wordprocessingml.document"}, data)

    async def fake_summariser(text, instruction):
        return "ملخص الجزء."

    monkeypatch.setattr("app.media.MediaStore", FakeStore)
    monkeypatch.setattr(doc_summary, "model_summariser", lambda: fake_summariser)

    body, note = _run(api_module._attachment_context(None, uuid.uuid4(), [str(uuid.uuid4())]))

    assert "ملخص المستند" in body
    assert "أجزاء" in note and "ملف الفقه.docx" in note
    assert len(body) < len(data)


def test_a_broken_file_says_it_plainly(monkeypatch):
    import uuid

    from app import api as api_module

    class FakeStore:
        def __init__(self, *args, **kwargs):
            pass

        async def read(self, owner_id, media_id, expected_sha256=None):
            return ({"filename": "تالف.docx",
                     "mime_type": "application/vnd.openxmlformats-officedocument"
                                  ".wordprocessingml.document"}, b"not a zip")

    monkeypatch.setattr("app.media.MediaStore", FakeStore)
    body, note = _run(api_module._attachment_context(None, uuid.uuid4(), [str(uuid.uuid4())]))
    assert body == ""
    assert "مفيش نص مقروء" in note
