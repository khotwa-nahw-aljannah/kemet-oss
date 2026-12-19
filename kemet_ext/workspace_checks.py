"""فحوصات عمليات مساحات العمل: GitHub، Notion، Dropbox، جهات الاتصال، وقواعد البيانات.

بنود دفعة ٨ (high): ١٠١١–١٠٢٤.
"""
from __future__ import annotations

# ---------------------------------------------------------------- ١٠١١–١٠١٤ GitHub

def github_comment(repo: dict, body: str) -> dict:
    """التعليق بيظهر علنًا لو المستودع عام، والنص بيتراجع قبل النشر (البند ١٠١١)."""
    if not repo.get("name"):
        return {"ok": False, "verdict": "المستودع مش محدد"}
    if not str(body or "").strip():
        return {"ok": False, "verdict": "تعليق فاضي"}
    public = bool(repo.get("public"))
    return {"ok": True, "repo": repo["name"], "public": public, "needs_review": True,
            "verdict": (f"تعليق على {repo['name']} ({'مستودع عام — الكل هيشوفه' if public else 'مستودع خاص'}) "
                        f"— محتاج مراجعة النص قبل النشر")}


def github_state_change(kind: str, current: str, wanted: str,
                        confirmed: bool = False) -> dict:
    """إغلاق Issue أو دمج PR بيأثر في ناس تانية، ومحتاج تأكيد واضح (البند ١٠١٢)."""
    allowed = {"issue": ("open", "closed"), "pull": ("open", "closed", "merged")}
    if kind not in allowed:
        return {"ok": False, "verdict": f"نوع مورد غير معروف: {kind}"}
    if wanted not in allowed[kind]:
        return {"ok": False, "verdict": f"الحالة {wanted} مش مناسبة لـ{kind}"}
    if wanted == current:
        return {"ok": True, "changed": False, "verdict": "الحالة زي ما هي"}
    if not confirmed:
        return {"ok": False, "changed": True, "needs_confirm": True,
                "verdict": f"تغيير الحالة من {current} لـ{wanted} بيأثر في ناس تانية — محتاج تأكيد واضح"}
    return {"ok": True, "changed": True, "verdict": f"الحالة هتتغير لـ{wanted}"}


def github_release(state: str, audience: str = "") -> dict:
    """draft وprerelease وpublished حالات مستقلة (البند ١٠١٣)."""
    states = ("draft", "prerelease", "published")
    if state not in states:
        return {"ok": False, "verdict": f"حالة إصدار غير معروفة: {state}"}
    if state == "published":
        return {"ok": True, "state": state, "needs_extra_approval": True,
                "audience": audience or "الكل",
                "verdict": "تحويل مسودة لإصدار منشور محتاج موافقة إضافية"}
    return {"ok": True, "state": state, "needs_extra_approval": False,
            "audience": "محدود",
            "verdict": "مسودة" if state == "draft" else "إصدار أولي مش منشور"}


def upload_vs_publish(branch: str, path: str, then: str = "") -> dict:
    """رفع الملف ≠ نشره، وممنوع merge أو release كخطوة ضمنية (البند ١٠١٤)."""
    if not str(branch or "").strip() or not str(path or "").strip():
        return {"ok": False, "verdict": "الفرع أو المسار مش محدد"}
    implied = str(then or "").lower() in ("merge", "release", "publish")
    return {"ok": True, "branch": branch, "path": path, "implied_publish": implied,
            "verdict": (f"رفع على فرع {branch} في {path} — والنشر عملية منفصلة"
                        if not implied else "طلب فيه نشر ضمني بعد الرفع — بيتفصل لخطوتين")}


# ---------------------------------------------------------------- ١٠١٥–١٠١٧ Notion

def notion_update(before_blocks, changed_ids, after_blocks) -> dict:
    """بنعدل الكتل المطلوبة بس، والباقي لازم يفضل زي ما هو (البند ١٠١٥)."""
    before = {b.get("id"): b.get("text") for b in before_blocks or []}
    after = {b.get("id"): b.get("text") for b in after_blocks or []}
    touched = [bid for bid in before if bid in after and before[bid] != after[bid]]
    extra = [bid for bid in touched if bid not in set(changed_ids or [])]
    if extra:
        return {"ok": False, "extra": extra,
                "verdict": "كتل اتغيرت من غير طلب: " + "، ".join(extra)}
    return {"ok": True, "changed": list(changed_ids or []),
            "verdict": f"اتعدل {len(changed_ids or [])} كتلة بس، والباقي زي ما هو"}


PROPERTY_TYPES = {"text": str, "date": str, "select": str, "relation": list,
                  "number": (int, float), "checkbox": bool}


def notion_row(schema: dict, row: dict) -> dict:
    """أنواع خصائص قاعدة البيانات لازم تتوافق قبل بناء الصف (البند ١٠١٦)."""
    problems = []
    for name, value in (row or {}).items():
        kind = (schema or {}).get(name)
        if kind is None:
            problems.append(f"{name}: مش من خصائص القاعدة")
            continue
        want = PROPERTY_TYPES.get(kind)
        if want is None:
            problems.append(f"{name}: نوع {kind} غير معروف")
            continue
        if isinstance(value, bool) and want is not bool:
            problems.append(f"{name}: متوقع {kind}")
        elif not isinstance(value, want):
            problems.append(f"{name}: متوقع {kind} وجاي {type(value).__name__}")
    if problems:
        return {"ok": False, "problems": problems,
                "verdict": "خصائص مش متوافقة: " + "؛ ".join(problems)}
    return {"ok": True, "verdict": f"كل الخصائص ({len(row or {})}) متوافقة مع القاعدة"}


def notion_relation(target: dict, allowed_types) -> dict:
    """الربط محتاج مورد موجود ونوع مناسب (البند ١٠١٧)."""
    if not target.get("id"):
        return {"ok": False, "verdict": "المورد المرتبط مش موجود"}
    if target.get("type") not in set(allowed_types or []):
        return {"ok": False, "type": target.get("type"),
                "verdict": f"نوع المورد {target.get('type')} مش من الأنواع المسموحة للعلاقة"}
    return {"ok": True, "verdict": f"الربط بـ{target['id']} متاح"}


# ---------------------------------------------------------------- ١٠١٨–١٠١٩ Dropbox

def dropbox_move(path: str, target_path: str, existing) -> dict:
    """النقل مبيستبدلش ملف تاني بنفس الاسم افتراضيًا (البند ١٠١٨)."""
    if existing:
        return {"ok": False, "conflict": existing, "policy": "منع الاستبدال",
                "verdict": f"فيه عنصر بنفس الاسم في الهدف ({existing}) — محتاج قرار قبل النقل"}
    return {"ok": True, "from": path, "to": target_path,
            "verdict": f"النقل من {path} لـ{target_path} من غير استبدال"}


def dropbox_share(path: str, requested: str = "team") -> dict:
    """مستوى المشاركة المطلوب بس، وممنوع توسيعه (البند ١٠١٩)."""
    levels = ("private", "team", "public")
    if requested not in levels:
        return {"ok": False, "verdict": f"مستوى مشاركة غير معروف: {requested}"}
    if requested == "public":
        return {"ok": False, "level": requested, "needs_explicit_approval": True,
                "verdict": "رابط عام لملف خاص محتاج موافقة صريحة على المستوى ده"}
    return {"ok": True, "level": requested,
            "verdict": f"مشاركة بمستوى {requested} لـ{path}"}


# ---------------------------------------------------------------- ١٠٢٠–١٠٢١ جهات الاتصال

def contacts_fields(needed, record: dict) -> dict:
    """الحقول اللازمة للعملية بس، وممنوع سحب كل البيانات (البند ١٠٢٠)."""
    allowed = {"name", "email", "phone"}
    want = [f for f in needed or [] if f in allowed]
    if not want:
        return {"ok": False, "verdict": "مفيش حقول مطلوبة معروفة"}
    extra = [k for k in (record or {}) if k not in want]
    return {"ok": True, "fields": {k: record.get(k) for k in want if k in (record or {})},
            "withheld": extra,
            "verdict": f"بيتعرض {len(want)} حقل بس، و{len(extra)} حقل مش داخل سياق النموذج"}


def contacts_export(records, single_id: str = "") -> dict:
    """التصدير الجماعي مقفول افتراضيًا، وسجل واحد عند الحاجة (البند ١٠٢١)."""
    rows = list(records or [])
    if not single_id:
        return {"ok": False, "count": len(rows),
                "verdict": f"تصدير جماعي لـ{len(rows)} جهة مقفول افتراضيًا — محتاج سجل محدد"}
    hit = next((r for r in rows if str(r.get("id")) == str(single_id)), None)
    if hit is None:
        return {"ok": False, "verdict": f"السجل {single_id} مش موجود"}
    return {"ok": True, "record": hit, "fields": sorted(hit.keys()),
            "verdict": f"تصدير سجل واحد ({len(hit)} حقل)"}


# ---------------------------------------------------------------- ١٠٢٢–١٠٢٤ قواعد البيانات

def db_scope(project: str, table: str, allowed) -> dict:
    """اسم المشروع والجدول المسموحين، وممنوع جدول حر من النموذج (البند ١٠٢٢)."""
    pairs = {(str(p), str(t)) for p, t in (allowed or [])}
    if not project or not table:
        return {"ok": False, "verdict": "المشروع أو الجدول مش محدد"}
    if (str(project), str(table)) not in pairs:
        return {"ok": False, "verdict": f"{project}.{table} مش من الجداول المسموحة"}
    return {"ok": True, "scope": f"{project}.{table}",
            "verdict": f"القراءة من {project}.{table} بس"}


def rls_result(rows, denied: bool = False) -> dict:
    """فاضي ≠ مرفوض: RLS بترجع صفر صفوف من غير خطأ (البند ١٠٢٣)."""
    if denied:
        return {"ok": False, "state": "مرفوض",
                "verdict": "الحساب الحالي مش عنده وصول للبيانات دي — مش إن البيانات مش موجودة"}
    if not rows:
        return {"ok": True, "state": "فاضي",
                "verdict": "مفيش صفوف مطابقة (ومش بنتجاوز سياسات الصفوف بمفتاح إداري)"}
    return {"ok": True, "state": "بيانات", "count": len(rows),
            "verdict": f"{len(rows)} صف مطابق"}


def query_cost(fields, page_size, full_table: bool = False) -> dict:
    """استعلام محدد الحقول والحجم، وممنوع جلب الجدول كله افتراضيًا (البند ١٠٢٤)."""
    if full_table:
        return {"ok": False, "verdict": "جلب الجدول كله ممنوع افتراضيًا — استخدم تصفية على الخادم"}
    if not fields:
        return {"ok": False, "verdict": "مفيش حقول محددة — الاستعلام غالي"}
    try:
        size = int(page_size)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "حجم الصفحة مش رقم"}
    if size <= 0 or size > 100:
        return {"ok": False, "verdict": f"حجم الصفحة {size} بره المدى (١–١٠٠)"}
    return {"ok": True, "fields": list(fields), "page_size": size,
            "verdict": f"{len(fields)} حقل و{size} سجل في الطلب"}
