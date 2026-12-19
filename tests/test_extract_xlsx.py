"""قراءة إكسل من غير حزمة خارجية: zip + XML بس."""

import io
import zipfile

from app.extract import MAX_EXTRACT_CHARS, extract, extract_xlsx

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def _book(rows, *, sheet2=None):
    """بيبني ملف xlsx صغير بنفسه — من غير openpyxl في الاختبار كمان."""
    index = {}

    def _register(row):
        for cell in row:
            index.setdefault(cell, len(index))
        return row

    for row in rows:
        _register(row)
    for row in sheet2 or []:
        _register(row)

    def _sheet(data):
        xml_rows = []
        for r, row in enumerate(data, start=1):
            # خلية نصية في xlsx: t="s" وv = ترتيب النص في sharedStrings.
            cells = "".join(
                f'<c r="{chr(65 + c)}{r}" t="s"><v>{index[cell]}</v></c>'
                for c, cell in enumerate(row))
            xml_rows.append(f'<row r="{r}">{cells}</row>')
        return (f'<?xml version="1.0"?><worksheet xmlns="{MAIN}">'
                f'<sheetData>{"".join(xml_rows)}</sheetData></worksheet>')

    strings = sorted(index, key=index.get)
    shared = "".join(f"<si><t>{cell}</t></si>" for cell in strings)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("xl/sharedStrings.xml",
                         f'<?xml version="1.0"?><sst xmlns="{MAIN}">{shared}</sst>')
        archive.writestr(
            "xl/workbook.xml",
            f'<?xml version="1.0"?><workbook xmlns="{MAIN}"><sheets>'
            f'<sheet name="الدرجات" sheetId="1" r:id="rId1" '
            f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>'
            f'</sheets></workbook>')
        archive.writestr("xl/worksheets/sheet1.xml", _sheet(rows))
        if sheet2:
            archive.writestr("xl/worksheets/sheet2.xml", _sheet(sheet2))
    return buffer.getvalue()


def test_cells_and_sheets_come_out_as_text():
    data = _book([["المادة", "الدرجة"], ["الفقه", "٤٨"], ["النحو", "٤٥"]],
                 sheet2=[["ملاحظة"], ["مراجعة يومية"]])
    got = extract_xlsx(data)
    assert got.kind == "xlsx"
    assert got.pages == 2
    assert "المادة\tالدرجة" in got.text
    assert "الفقه\t٤٨" in got.text
    assert "الدرجات" in got.text and "مراجعة يومية" in got.text
    assert "ورقة 2" in got.text


def test_a_long_sheet_is_cut_and_says_so():
    rows = [[f"صف {i}", "قيمة"] for i in range(2000)]
    got = extract_xlsx(_book(rows), max_chars=200)
    assert got.truncated is True
    assert len(got.text) <= 200


def test_a_broken_zip_is_empty_not_an_exception():
    got = extract_xlsx(b"not a zip at all")
    assert got.text == "" and got.kind == "xlsx"


def test_the_mime_route_reads_xlsx():
    data = _book([["أ", "ب"]])
    got = extract(data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert got.kind == "xlsx" and "أ\tب" in got.text


def test_old_xls_is_named_as_unsupported():
    got = extract(b"\xd0\xcf\x11\xe0", "application/vnd.ms-excel")
    assert got.kind == "xls-unsupported" and got.text == ""


def test_a_file_that_claims_xlsx_but_is_not_a_zip_is_rejected():
    from app.media import _sniff_ok

    assert _sniff_ok(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        _book([["أ"]])) is True
    assert _sniff_ok(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        b"\xd0\xcf\x11\xe0old excel") is False


def _docx(paragraphs):
    import io as _io
    import zipfile as _zip

    body = "".join(
        "<w:p><w:r><w:t>{}</w:t></w:r></w:p>".format(text)
        for text in paragraphs)
    xml = ('<?xml version="1.0"?><w:document '
           'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           f'<w:body>{body}</w:body></w:document>')
    buffer = _io.BytesIO()
    with _zip.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return buffer.getvalue()


def test_docx_paragraphs_come_out_as_lines():
    from app.extract import extract_docx

    got = extract_docx(_docx(["باب الطهارة", "الماء طهور لا ينجسه شيء"]))
    assert got.kind == "docx"
    assert "باب الطهارة" in got.text
    assert "الماء طهور لا ينجسه شيء" in got.text.splitlines()[1]


def test_a_docx_without_document_xml_is_empty():
    import io as _io
    import zipfile as _zip

    buffer = _io.BytesIO()
    with _zip.ZipFile(buffer, "w") as archive:
        archive.writestr("word/other.xml", "<x/>")
    from app.extract import extract_docx

    got = extract_docx(buffer.getvalue())
    assert got.text == "" and got.kind == "docx"


def test_old_doc_is_named_as_unsupported():
    got = extract(b"\xd0\xcf\x11\xe0", "application/msword")
    assert got.kind == "legacy-office-unsupported"


def test_an_old_excel_file_tells_the_user_what_to_do():
    got = extract(b"\xd0\xcf\x11\xe0", "application/vnd.ms-excel")
    assert "xls" in got.note() and "xlsx" in got.note()


def test_an_old_word_file_tells_the_user_what_to_do():
    got = extract(b"\xd0\xcf\x11\xe0", "application/msword")
    assert "doc" in got.note() and "docx" in got.note()


def test_a_scanned_file_still_says_it_is_a_scan_not_a_format_problem():
    got = extract(b"\x89PNG\r\n\x1a\n", "image/png")
    assert "صورة ممسوحة" in got.note()
