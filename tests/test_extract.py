"""استخراج نص من PDF — بملفات حقيقية نبنيها في التست، مش ملفات وهمية."""
from __future__ import annotations

from app import extract


def make_pdf(*page_texts: str) -> bytes:
    """PDF بسيط بصفحات نصية (أو صفحة فاضية لو النص فاضي)."""
    objects: list[bytes] = []
    font_id = 2 + len(page_texts) * 2
    kids = " ".join(f"{3 + i * 2} 0 R" for i in range(len(page_texts)))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_texts)} >>".encode())
    for index, text in enumerate(page_texts):
        content_id = 4 + index * 2
        objects.append(
            (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
             f"/Contents {content_id} 0 R "
             f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>").encode())
        stream = f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode()
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
                       + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n"
            f"{xref_at}\n%%EOF\n").encode()
    return bytes(out)


def test_pdf_text_is_really_extracted():
    data = make_pdf("KEMET physics chapter one")

    result = extract.extract_pdf(data)

    assert "KEMET physics chapter one" in result.text
    assert result.pages == 1
    assert result.pages_without_text == 0
    assert result.truncated is False
    assert "قريت 1 صفحة من 1" in result.note()


def test_a_scanned_page_is_reported_not_invented():
    data = make_pdf("")            # صفحة صور: مفيش طبقة نص

    result = extract.extract_pdf(data)

    assert result.text == ""
    assert result.needs_ocr is True
    assert "مفيش فيه نص مقروء" in result.note()


def test_mixed_document_counts_the_pages_it_could_not_read():
    data = make_pdf("page one has text", "")

    result = extract.extract_pdf(data)

    assert "page one has text" in result.text
    assert result.pages == 2
    assert result.pages_without_text == 1
    assert result.needs_ocr is False
    assert "1 صفحة صور" in result.note()


def test_a_long_document_is_cut_and_says_so():
    data = make_pdf("x" * 500)

    result = extract.extract_pdf(data, max_chars=120)

    assert len(result.text) <= 120
    assert result.truncated is True
    assert "وقفت عند أول" in result.note()


def test_images_are_not_pretended_to_be_read():
    result = extract.extract(b"\x89PNG\r\n\x1a\n", "image/png")

    assert result.text == ""
    assert result.needs_ocr is True
    assert result.kind == "image"


def test_plain_text_files_are_read():
    result = extract.extract("سؤال في الفيزياء".encode(), "text/plain")

    assert result.text == "سؤال في الفيزياء"
    assert result.kind == "text"
