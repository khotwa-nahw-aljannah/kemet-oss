"""PDF صفحاته صور: بتتقرا بالـOCR، ومفيش مزوّد يعني سطر صريح مش تخمين."""

from __future__ import annotations

import base64
import io
import uuid

import pytest

from app import pdf_ocr as ocr

# أصغر JPEG صالح (1×1) — عشان الاختبار مايحتاجش Pillow ولا شبكة.
JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
    "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPDs0NDT/wAALCAABAAEBAREA/8QAFAABAAAAAAAA"
    "AAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q=="
)


def make_pdf(*pages: tuple[str, str]) -> bytes:
    """PDF بصفحات محدّدة: ("text", "نص") أو ("image", "").

    مبني بإيد عشان الاختبار مايعتمدش على حزمة توليد PDF.
    """
    objects: dict[int, bytes] = {}
    font_id = 3 + len(pages) * 2          # بعد الكتالوج والصفحات ومحتوياتها
    image_id = font_id + 1
    kids = " ".join(f"{3 + i * 2} 0 R" for i in range(len(pages)))
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode()
    for index, (kind, text) in enumerate(pages):
        page_id = 3 + index * 2
        content_id = page_id + 1
        if kind == "image":
            current_image = image_id
            image_id += 1
            objects[page_id] = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
                f"/Contents {content_id} 0 R "
                f"/Resources << /XObject << /Im0 {current_image} 0 R >> >> >>").encode()
            objects[current_image] = (
                f"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 "
                f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
                f"/Length {len(JPEG)} >>\nstream\n").encode() + JPEG + b"\nendstream"
            stream = b"q 200 0 0 200 0 0 cm /Im0 Do Q"
        else:
            objects[page_id] = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
                f"/Contents {content_id} 0 R "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>").encode()
            stream = f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode()
        objects[content_id] = (b"<< /Length " + str(len(stream)).encode()
                               + b" >>\nstream\n" + stream + b"\nendstream")
    objects[font_id] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"

    out = bytearray(b"%PDF-1.4\n")
    offsets: dict[int, int] = {}
    for number in sorted(objects):
        offsets[number] = len(out)
        out += f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n"
    size = max(objects) + 1
    xref_at = len(out)
    out += f"xref\n0 {size}\n".encode()
    out += b"0000000000 65535 f \n"
    for number in range(1, size):
        offset = offsets.get(number, 0)
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n"
            f"{xref_at}\n%%EOF\n").encode()
    return bytes(out)


def scanned_pdf() -> bytes:
    return make_pdf(("image", ""))


class _Reader:
    """قارئ وهمي بيسجّل اللي اتبعتله ويرجّع نص ثابت."""

    def __init__(self, text="الاسم: أحمد\nالدرس: النحو", *, fail_first=False):
        self.text = text
        self.fail_first = fail_first
        self.calls: list[list[tuple[str, bytes]]] = []

    async def __call__(self, images):
        self.calls.append(list(images))
        if self.fail_first and len(self.calls) == 1:
            raise RuntimeError("429")
        return self.text


async def test_the_scan_page_is_found_and_read():
    reader = _Reader()
    result = await ocr.read_scanned_pdf(scanned_pdf(), reader=reader)

    assert result.text == "الاسم: أحمد\nالدرس: النحو"
    assert result.pages_read == 1
    assert result.unavailable is False
    assert "OCR" in result.note


async def test_the_reader_receives_the_page_image_itself():
    reader = _Reader()
    await ocr.read_scanned_pdf(scanned_pdf(), reader=reader)

    mime, payload = reader.calls[0][0]
    assert mime == "image/jpeg"
    assert payload.startswith(b"\xff\xd8")          # JPEG حقيقي مش نص


async def test_a_page_with_a_text_layer_is_not_sent_to_vision():
    data = make_pdf(("text", "Newton second law"))
    found = ocr.page_images(data)

    assert found.images == []
    result = await ocr.read_scanned_pdf(data, reader=_Reader())
    assert result.text == ""
    assert result.pages_tried == 0


async def test_no_vision_provider_gives_an_honest_note(monkeypatch):
    monkeypatch.setattr(ocr, "default_reader", lambda: None)
    result = await ocr.read_scanned_pdf(scanned_pdf())

    assert result.text == ""
    assert result.unavailable is True
    assert "مش هخمّن" in result.note


async def test_a_broken_page_does_not_lose_the_rest():
    data = make_pdf(("image", ""), ("image", ""))
    reader = _Reader(fail_first=True)
    result = await ocr.read_scanned_pdf(data, reader=reader)

    assert result.pages_tried == 2
    assert result.pages_read == 1
    assert result.text.startswith("الاسم")


async def test_an_empty_reading_is_not_passed_off_as_text():
    reader = _Reader(text="لا شيء")
    result = await ocr.read_scanned_pdf(scanned_pdf(), reader=reader)

    assert result.text == ""
    assert "مفيش نص واضح" in result.note


async def test_the_ocr_text_reaches_the_model_and_the_user_is_told(
    tmp_path, monkeypatch, db_session_factory
):
    """من أول الرفع لحد رسالة الموديل: نص السكانر بيوصل، والمستخدم بيعرف إنه OCR."""
    from app import config as config_module
    from tests.test_chat_attachments import build_client

    monkeypatch.setattr(config_module.settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(ocr, "default_reader", lambda: _Reader("الخلية وحدة بناء الكائن"))

    media_id = str(uuid.uuid4())
    records = {media_id: {"filename": "scan.pdf", "mime_type": "application/pdf",
                          "data": scanned_pdf()}}
    client, provider = build_client(monkeypatch, records, db_session_factory)
    from app import model_registry, tiers
    from types import SimpleNamespace

    monkeypatch.setattr(tiers, "chain", lambda *_: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build", lambda *_: provider)

    with client.stream("POST", "/api/chat/stream",
                       json={"message": "اشرحلي اللي في الصورة",
                             "media_ids": [media_id]}) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert provider.prompts and "الخلية وحدة بناء الكائن" in provider.prompts[0], body
    assert "OCR" in body
    assert '"done": true' in body
