"""استخراج نص من الملفات اللي الطالب بيرفعها — قبل ما تروح للموديل.

القاعدة: الملف بيترفع ويتخزن، ولازم يتحوّل لنص **قبل** ما الموديل يشوفه.
لو الصفحة صورة أو ممسوحة (مفيش طبقة نص)، بنقولها صريح بدل ما نبعت صفحة
فاضية للموديل وندّي إحساس كاذب إننا قريناها.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# أقصى عدد حروف بنبعتها للموديل من ملف واحد. الباقي بيتقص ونقول للمستخدم.
MAX_EXTRACT_CHARS = 12_000


@dataclass
class Extracted:
    text: str = ""
    pages: int = 0
    pages_without_text: int = 0
    truncated: bool = False
    kind: str = ""

    @property
    def needs_ocr(self) -> bool:
        """صفحات فيها صور بس — محتاجة OCR أو قراءة صورة بالموديل."""
        return self.pages > 0 and self.pages_without_text == self.pages

    UNSUPPORTED_NOTES = {
        "xls-unsupported": "ملف Excel قديم (.xls) — حوّله لـ.xlsx وأنا أقراه.",
        "legacy-office-unsupported": "صيغة أوفيس قديمة (.doc/.ppt) — حوّلها لـ.docx/.pptx وأنا أقراها.",
    }

    def note(self) -> str:
        """سطر عربي يبان للمستخدم: إيه اللي اتقرا فعلًا."""
        if not self.text.strip():
            unsupported = self.UNSUPPORTED_NOTES.get(self.kind)
            if unsupported:
                return unsupported
            return "الملف مفيش فيه نص مقروء (غالبًا صورة ممسوحة)."
        bits = [f"قريت {self.pages - self.pages_without_text} صفحة من {self.pages}"]
        if self.pages_without_text:
            bits.append(f"{self.pages_without_text} صفحة صور مفيش فيها نص")
        if self.truncated:
            bits.append(f"وقفت عند أول {MAX_EXTRACT_CHARS} حرف")
        return " · ".join(bits)


def extract_pdf(data: bytes, *, max_chars: int = MAX_EXTRACT_CHARS) -> Extracted:
    """نص PDF حقيقي (طبقة النص). الصفحات الممسوحة بتتعدّ ومش بتتخترع."""
    from pypdf import PdfReader
    from io import BytesIO

    reader = PdfReader(BytesIO(data))
    parts: list[str] = []
    empty = 0
    total = 0
    truncated = False
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001 — صفحة تالفة ماتوقفش الملف كله
            text = ""
        text = " ".join(text.split())
        if not text:
            empty += 1
            continue
        if total + len(text) > max_chars:
            parts.append(text[: max(0, max_chars - total)])
            truncated = True
            break
        parts.append(text)
        total += len(text)
    return Extracted(text="\n\n".join(parts).strip(), pages=len(reader.pages),
                     pages_without_text=empty, truncated=truncated, kind="pdf")


def extract_docx(data: bytes, *, max_chars: int = MAX_EXTRACT_CHARS) -> Extracted:
    """قراءة وورد (.docx) من غير حزمة: zip جواه `word/document.xml`.

    كل `<w:p>` فقرة، والنص جوه `<w:t>`. الجداول بتطلع صفوف سطر لكل صف.
    """
    import zipfile
    from io import BytesIO
    from xml.etree import ElementTree

    word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

    try:
        archive = zipfile.ZipFile(BytesIO(data))
        xml = archive.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        return Extracted(text="", pages=0, kind="docx")

    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return Extracted(text="", pages=0, kind="docx")

    lines: list[str] = []
    for paragraph in root.iter(f"{word}p"):
        text = "".join(node.text or "" for node in paragraph.iter(f"{word}t"))
        text = " ".join(text.split())
        if text:
            lines.append(text)

    full = "\n".join(lines).strip()
    truncated = len(full) > max_chars
    return Extracted(text=full[:max_chars], pages=1,
                     pages_without_text=0 if full else 1,
                     truncated=truncated, kind="docx")


def extract_xlsx(data: bytes, *, max_chars: int = MAX_EXTRACT_CHARS) -> Extracted:
    """قراءة إكسل (.xlsx) من غير أي حزمة خارجية.

    ملف xlsx هو zip جواه XML: `xl/sharedStrings.xml` للنصوص المشتركة و
    `xl/worksheets/sheetN.xml` للخلايا. قراءتهم بـzipfile + ElementTree
    بيغني عن `openpyxl` — يعني مفيش حزمة جديدة في صورة النشر.
    """
    import re
    import zipfile
    from io import BytesIO
    from xml.etree import ElementTree

    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

    def _text(node) -> str:
        # النص ممكن يكون متقطّع على كذا run جوه الخلية.
        return "".join(part.text or "" for part in node.iter(
            "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))

    try:
        archive = zipfile.ZipFile(BytesIO(data))
    except zipfile.BadZipFile:
        return Extracted(text="", pages=0, kind="xlsx")

    shared: list[str] = []
    if "xl/sharedStrings.xml" in archive.namelist():
        root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
        shared = [_text(item) for item in root.findall("m:si", ns)]

    sheet_names = [name for name in archive.namelist()
                   if re.match(r"xl/worksheets/sheet\d+\.xml$", name)]
    sheets = sorted(sheet_names,
                    key=lambda name: int(re.findall(r"(\d+)", name)[-1]))

    # أسماء الأوراق من المصنّف: «الدرجات» أ useful من «ورقة 1».
    titles: list[str] = []
    if "xl/workbook.xml" in archive.namelist():
        book = ElementTree.fromstring(archive.read("xl/workbook.xml"))
        titles = [sheet.get("name") or "" for sheet in book.findall("m:sheets/m:sheet", ns)]
    parts: list[str] = []
    total = 0
    truncated = False
    for index, name in enumerate(sheets, start=1):
        root = ElementTree.fromstring(archive.read(name))
        rows: list[str] = []
        for row in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
            cells: list[str] = []
            for cell in row.findall("m:c", ns):
                kind = cell.get("t")
                if kind == "inlineStr":
                    cells.append(_text(cell))
                    continue
                value = cell.find("m:v", ns)
                if value is None or value.text is None:
                    cells.append("")
                    continue
                if kind == "s":
                    try:
                        cells.append(shared[int(value.text)])
                    except (ValueError, IndexError):
                        cells.append("")
                else:
                    cells.append(value.text)
            line = "\t".join(cells).rstrip()
            if line:
                rows.append(line)
        title = titles[index - 1].strip() if index - 1 < len(titles) else ""
        block = f"{title or f'ورقة {index}'}:\n" + "\n".join(rows)
        if total + len(block) > max_chars:
            parts.append(block[: max(0, max_chars - total)])
            truncated = True
            break
        parts.append(block)
        total += len(block)
    return Extracted(text="\n\n".join(parts).strip(), pages=len(sheets),
                     pages_without_text=sum(1 for part in parts if not part.strip()),
                     truncated=truncated, kind="xlsx")


def extract(data: bytes, mime_type: str, *, max_chars: int = MAX_EXTRACT_CHARS) -> Extracted:
    """بيوزّع على النوع. الصور بترجع فاضية عن قصد لحد ما vision يتوصل."""
    mime = (mime_type or "").lower()
    if mime == "application/pdf":
        return extract_pdf(data, max_chars=max_chars)
    if mime in ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "application/vnd.ms-excel.sheet.macroEnabled.12"):
        return extract_xlsx(data, max_chars=max_chars)
    if mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return extract_docx(data, max_chars=max_chars)
    if mime in ("application/msword", "application/vnd.ms-powerpoint"):
        # الصيغ القديمة (doc/ppt) ثنائية — محتاجة حزمة، بنقولها صريح.
        return Extracted(text="", pages=0, kind="legacy-office-unsupported")
    if mime == "application/vnd.ms-excel":
        # xls القديم (صيغة ثنائية) محتاج حزمة تانية — بنقولها بدل ما نفشل بسكوت.
        return Extracted(text="", pages=0, kind="xls-unsupported")
    if mime.startswith("text/"):
        text = data.decode("utf-8", "replace")
        cut = text[:max_chars]
        return Extracted(text=cut.strip(), pages=1, truncated=len(text) > max_chars,
                         kind="text")
    if mime.startswith("image/"):
        return Extracted(text="", pages=1, pages_without_text=1, kind="image")
    return Extracted(text="", pages=0, kind="other")
