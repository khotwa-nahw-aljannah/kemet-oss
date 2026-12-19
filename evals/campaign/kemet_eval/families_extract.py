"""Reading real files: PDF text, docx, csv, and the honest answer when there is none.

Fixtures are built at test time with the standard library alone (zipfile for
docx/xlsx, a hand-written PDF object graph), so the repo carries no binaries and
the expected text is visible in the code next to the assertion.
"""
from __future__ import annotations
import io, zipfile

# ---------------------------------------------------------------- fixtures
def make_docx(paragraphs):
    body = "".join(
        f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>' for text in paragraphs)
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                f'<w:body>{body}</w:body></w:document>')
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
             'officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def make_pdf(pages):
    """A minimal but valid PDF with a real text layer, one page per string."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{3 + index * 2} 0 R" for index in range(len(pages)))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>")
    font_id = 3 + len(pages) * 2
    for index, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                       f"/Contents {4 + index * 2} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = "%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n"
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode()


DOCX_AR = ["الخلية وحدة بناء الكائن الحي", "النواة مركز التحكم في الخلية"]
DOCX_EN = ["The cell is the unit of life", "Energy is never created from nothing"]
PDF_EN = [["The past perfect tense describes an earlier past"],
          ["Photosynthesis converts light into chemical energy"]]
CSV_AR = "المادة,الدرجة\nالكيمياء,45\nالفيزياء,38\n"

CASES = [
    ("docx_arabic", lambda: (make_docx(DOCX_AR), "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                             ["الخلية وحدة بناء الكائن الحي", "النواة"])),
    ("docx_english", lambda: (make_docx(DOCX_EN), "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                              ["The cell is the unit of life", "Energy"])),
    ("pdf_single", lambda: (make_pdf(PDF_EN[0]), "application/pdf", ["past perfect tense"])),
    ("pdf_two_pages", lambda: (make_pdf([PDF_EN[0][0], PDF_EN[1][0]]), "application/pdf",
                               ["past perfect tense", "Photosynthesis"])),
    ("csv_arabic", lambda: (CSV_AR.encode(), "text/csv", ["الكيمياء", "45", "الفيزياء"])),
    ("text_plain", lambda: ("درس النحو: الفاعل مرفوع".encode(), "text/plain", ["الفاعل مرفوع"])),
]


def gen_extract(n, seed):
    cases = []
    for name, build in CASES:
        data, mime, must = build()
        cases.append({"family": "extract", "payload": {"name": name, "mime": mime},
                      "expect": {"must": must}, "build": name,
                      "why": f"the text of a real {name} file must come back as it was written"})
    # a file that is not what it claims: no text may be invented
    cases.append({"family": "extract_empty", "payload": {"name": "garbage", "mime": "application/pdf"},
                  "expect": {"no_invention": True},
                  "why": "a broken PDF must not produce text nobody wrote"})
    return cases[:n]


def build_fixture(name):
    for case_name, build in CASES:
        if case_name == name:
            return build()
    return b"not a real file at all", "application/pdf", []


def extract_capacity():
    return len(CASES) + 1


FAMILIES = {"extract": (gen_extract, extract_capacity)}
