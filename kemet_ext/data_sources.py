"""جودة بيانات المصادر الخارجية: عمق البحث، الترتيب، تواريخ السجل، الطقس،
مواقيت الصلاة، النص القرآني والتفسير، الكتب، والاستشهاد العلمي.

بنود دفعة ٨: ٩٦٩–٩٨٢.
"""
from __future__ import annotations

from datetime import datetime, timedelta

# ---------------------------------------------------------------- ٩٦٩–٩٧٠ البحث

def search_budget(pages: int, records: int, *, max_pages: int = 5,
                  max_records: int = 100) -> dict:
    """سقف صفحات وسقف سجلات لكل أداة بحث (البند ٩٦٩)."""
    if pages > max_pages:
        return {"ok": False, "stop": True, "pages": pages,
                "verdict": f"وصلنا سقف الصفحات ({max_pages}) — بنوقف وبنقول إن النتائج جزئية"}
    if records > max_records:
        return {"ok": False, "stop": True, "records": records,
                "verdict": f"وصلنا سقف السجلات ({max_records}) — النتائج جزئية"}
    return {"ok": True, "stop": False, "pages": pages, "records": records,
            "verdict": f"{pages} صفحة و{records} سجل — جوه الحدود"}


def page_consistency(ids_by_page, ordered: bool = False) -> dict:
    """الترتيب بين الصفحات: عناصر مكررة أو مفقودة = النتائج مش متسقة (البند ٩٧٠)."""
    seen, dupes = set(), []
    for page in ids_by_page or []:
        for item in page:
            if item in seen:
                dupes.append(item)
            seen.add(item)
    if dupes:
        return {"consistent": False, "duplicates": dupes,
                "verdict": "عناصر مكررة بين الصفحات: " + "، ".join(str(d) for d in dupes[:5])}
    if not ordered:
        return {"consistent": True, "duplicates": [], "snapshot": True,
                "verdict": "النتايج متسقة، بس من غير ترتيب ثابت — بتتعرض كلقطة وقتية"}
    return {"consistent": True, "duplicates": [], "snapshot": False,
            "verdict": "النتايج متسقة ومرتبة"}


# ---------------------------------------------------------------- ٩٧١ التواريخ

def dated(label: str, value: str) -> dict:
    """created_at مش updated_at — النوع بيظهر جنب القيمة (البند ٩٧١)."""
    names = {"created": "تاريخ الإنشاء", "updated": "آخر تحديث",
             "published": "تاريخ النشر", "uploaded": "تاريخ الرفع"}
    name = names.get(str(label))
    if name is None:
        return {"ok": False, "verdict": f"نوع تاريخ غير معروف: {label}"}
    return {"ok": True, "kind": label, "label": name, "text": f"{name}: {value}",
            "verdict": f"{name}: {value}"}


# ---------------------------------------------------------------- ٩٧٢–٩٧٣ الطقس

def weather_freshness(observed_at: str, now: str, max_age_minutes: int = 90) -> dict:
    """بيانات الطقس ليها عمر، والرصد بيتفرّق عن التوقع (البند ٩٧٢)."""
    try:
        observed = datetime.fromisoformat(str(observed_at))
        current = datetime.fromisoformat(str(now))
    except (ValueError, TypeError):
        return {"ok": False, "verdict": "وقت الرصد غير معروف — مفيش وصف للحالة الحالية"}
    age = (current - observed).total_seconds() / 60
    if age > int(max_age_minutes):
        return {"ok": False, "age_minutes": round(age),
                "verdict": f"البيانات عمرها {age:.0f} دقيقة — دي مش حالة حالية"}
    return {"ok": True, "age_minutes": round(age),
            "verdict": f"رصد حديث (عمره {age:.0f} دقيقة)"}


def weather_compare(first: dict, second: dict) -> dict:
    """مصدرين للطقس: المقارنة بعد تطابق الموقع والوقت والوحدة (البند ٩٧٣)."""
    if first.get("place") != second.get("place"):
        return {"ok": False, "verdict": "المكان مختلف — مفيش مقارنة"}
    if first.get("at") != second.get("at"):
        return {"ok": False, "verdict": "الوقت مختلف — مفيش مقارنة"}
    if first.get("unit") != second.get("unit"):
        return {"ok": False, "verdict": "الوحدة مختلفة — مفيش مقارنة"}
    diff = float(first.get("temp")) - float(second.get("temp"))
    if abs(diff) < 0.5:
        return {"ok": True, "same": True, "diff": 0.0,
                "verdict": f"المصدرين متفقين ({first.get('temp')}{first.get('unit')})"}
    return {"ok": True, "same": False, "diff": round(diff, 1),
            "sources": {first.get("source"): first.get("temp"),
                        second.get("source"): second.get("temp")},
            "verdict": f"المصدرين مختلفين بـ{diff:+.1f}{first.get('unit')} — "
                       f"بنعرض الاتنين بأسمائهم من غير متوسط مخترع"}


# ---------------------------------------------------------------- ٩٧٤–٩٧٥ الصلاة

def prayer_location(place: str, lat=None, lon=None) -> dict:
    """مواقيت الصلاة محتاجة موقع محدد، ومفيش مدينة افتراضية بصمت (البند ٩٧٤)."""
    if lat is None or lon is None:
        return {"ok": False, "place": place,
                "verdict": "مفيش إحداثيات — محتاج تحدد مكانك، مش هنفترض مدينة"}
    return {"ok": True, "place": place, "lat": lat, "lon": lon,
            "verdict": f"المواقيت لمكان محدد ({place})"}


METHODS = {"egyptian": "الهيئة المصرية العامة للمساحة",
           "umm_al_qura": "أم القرى (مكة)",
           "mwl": "رابطة العالم الإسلامي",
           "isna": "الجمعية الإسلامية بأمريكا الشمالية"}


def prayer_method(method: str, failed_source: bool = False) -> dict:
    """طريقة الحساب بتتقال، ومابتتغيرش لوحدها لو المصدر فشل (البند ٩٧٥)."""
    label = METHODS.get(str(method))
    if label is None:
        return {"ok": False, "verdict": f"طريقة حساب غير معروفة: {method}"}
    if failed_source:
        return {"ok": False, "method": method, "label": label,
                "verdict": f"المصدر فشل — مش بنغيّر الطريقة لوحدنا، الطريقة المعتمدة: {label}"}
    return {"ok": True, "method": method, "label": label,
            "verdict": f"المواقيت بطريقة {label}"}


def prayer_methods_compare(methods) -> dict:
    """مقارنة الطرق لما الطالب يطلب، مع توضيح إنها إعدادات حسابية (البند ٩٧٥)."""
    rows = [{"method": m, "label": METHODS[m]} for m in methods or [] if m in METHODS]
    if len(rows) < 2:
        return {"ok": False, "rows": rows, "verdict": "محتاج طريقتين على الأقل للمقارنة"}
    return {"ok": True, "rows": rows, "note": "دي فروق حسابية مش خطأ في البيانات",
            "verdict": "مقارنة " + "، ".join(r["label"] for r in rows)}


# ---------------------------------------------------------------- ٩٧٦–٩٧٩ القرآن

def quran_text(source: str, text: str, edition: str = "") -> dict:
    """النص القرآني بيتعرض زي ما رجع من مصدره من غير إعادة تشكيل (البند ٩٧٦)."""
    if not str(source or "").strip():
        return {"ok": False, "verdict": "النص من غير مصدر — مرفوض"}
    body = str(text or "")
    reshaped = body != body.strip() or "  " in body
    return {"ok": True, "text": body.strip() if not reshaped else body,
            "source": source, "edition": edition, "unchanged": True,
            "verdict": f"النص كما هو من {source}" + (f" ({edition})" if edition else "")}


def verse_ref(surah: int, ayah: int, *, max_ayah: int | None = None) -> dict:
    """سورة وآية بمعرفين رقميين، والرقم لازم يكون موجود في السورة (البند ٩٧٧)."""
    if not (1 <= int(surah) <= 114):
        return {"ok": False, "verdict": f"رقم السورة {surah} غلط"}
    if int(ayah) < 1:
        return {"ok": False, "verdict": "رقم الآية لازم يبدأ من ١"}
    if max_ayah is not None and int(ayah) > int(max_ayah):
        return {"ok": False, "verdict": f"السورة {surah} ملهاش آية {ayah}"}
    return {"ok": True, "surah": int(surah), "ayah": int(ayah),
            "key": f"{int(surah)}:{int(ayah)}",
            "verdict": f"الإحالة {surah}:{ayah}"}


def verse_layers(payload: dict) -> dict:
    """نص الآية والترجمة والتفسير حقول منفصلة، وممنوع ضمّها (البند ٩٧٨)."""
    layers = {k: str(payload.get(k) or "").strip()
              for k in ("arabic", "translation", "tafsir")}
    if not layers["arabic"]:
        return {"ok": False, "verdict": "مفيش نص عربي في الاستجابة"}
    combined = " ".join(v for v in layers.values() if v)
    mixed = sum(1 for v in layers.values() if v) > 1 and \
        any(layers[a] in layers[b] for a in layers for b in layers if a != b)
    if mixed:
        return {"ok": False, "layers": layers,
                "verdict": "الطبقات مدموجة في بعضها — لازم تنفصل قبل العرض"}
    return {"ok": True, "layers": layers,
            "verdict": "النص والترجمة والتفسير منفصلين ومصدر كل طبقة ظاهر"}


def tafsir_attribution(book: str, author: str, text: str = "") -> dict:
    """التفسير لازم يتقال بكتابه ومؤلفه، وإلا ميتنسبش لمصدر معيّن (البند ٩٧٩)."""
    if not str(book or "").strip() or not str(author or "").strip():
        return {"ok": False, "attributed": False,
                "verdict": "مفيش بيانات إسناد — بيتعرض «نص تفسيري من غير مصدر محدد» مش تفسير معيّن"}
    return {"ok": True, "attributed": True, "label": f"{book} — {author}",
            "verdict": f"التفسير من {book} لـ{author}"}


# ---------------------------------------------------------------- ٩٨٠–٩٨٢ الكتب والأبحاث

def book_edition(record: dict) -> dict:
    """الطبعات المختلفة مابتدمجش بالعنوان لوحده (البند ٩٨٠)."""
    keys = {k: record.get(k) for k in ("edition_id", "publisher", "year")}
    known = [k for k, v in keys.items() if v]
    if "edition_id" not in keys or not keys["edition_id"]:
        return {"ok": False, "known": known,
                "verdict": "مفيش معرّف طبعة — ممنوع دمج النتائج بالعنوان لوحده"}
    label = "، ".join(f"{k}: {keys[k]}" for k in ("publisher", "year") if keys[k])
    return {"ok": True, "edition_id": keys["edition_id"],
            "verdict": f"طبعة {keys['edition_id']}" + (f" ({label})" if label else "")}


def citation_fields(record: dict) -> dict:
    """الاستشهاد العلمي: الحقول المتاحة بس، ومفيش اختراع مجلة أو DOI (البند ٩٨١)."""
    available = {k: record[k] for k in ("title", "authors", "published", "uploaded",
                                        "journal", "doi", "url") if record.get(k)}
    missing = [k for k in ("authors", "published", "journal", "doi") if not record.get(k)]
    return {"available": available, "missing": missing,
            "verdict": ("المرجع ناقص: " + "، ".join(missing) + " — بيتعرض المتاح بس"
                        if missing else "بيانات المرجع كاملة")}


def publication_status(record: dict) -> dict:
    """النسخة الأولية (preprint) مابتتعرضش كورقة محكمة (البند ٩٨٢)."""
    kind = str(record.get("type") or "").lower()
    has_doi = bool(record.get("doi"))
    if kind in ("preprint", "posted-content"):
        return {"ok": True, "status": "preprint",
                "label": "نسخة أولية (preprint) — مش ورقة محكمة",
                "verdict": "بيتعرض كنسخة أولية مش محكمة"}
    if kind in ("article", "journal-article") and record.get("journal"):
        return {"ok": True, "status": "محكمة", "label": f"منشورة في {record['journal']}",
                "verdict": "منشورة في مجلة محكمة"}
    return {"ok": True, "status": "غير معروف",
            "label": "حالة النشر مش معروفة" + (" (فيه DOI بس مش دليل تحكيم)" if has_doi else ""),
            "verdict": "مفيش دليل تحكيم — مفيش ادعاء"}
