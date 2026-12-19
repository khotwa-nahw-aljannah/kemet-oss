"""تصدير واستيراد المحادثة (البند ٤٣ في خطة ١١:٣٥): ملف واحد ياخد المحادثة معاه
ويرجعها على أي جهاز، بلا فقد وبلا تكرار.

الشكل: JSON فيه `version` و`exported_at` و`messages` (كل رسالة: من/النص/الوقت).
الاستيراد بيرفض الملفات المشوهة أو النسخة الأحدث من اللي بيفهمها، وبيتجاهل المكرر.
"""
from __future__ import annotations

import json
import re

VERSION = 1


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def export_conversation(messages, exported_at: str = "") -> dict:
    """تصدير المحادثة لشكل JSON واضح."""
    rows = [r for r in (messages or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش رسائل للتصدير"}
    out = []
    for i, r in enumerate(rows):
        text = _w(r.get("text"))
        if not text:
            return {"ok": False, "verdict": f"الرسالة {i + 1} فاضية — التصدير موقوف"}
        out.append({"from": _w(r.get("from")) or "غير معروف",
                    "text": text, "at": _w(r.get("at"))})
    payload = {"version": VERSION, "exported_at": _w(exported_at), "messages": out}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    return {"ok": True, "payload": payload, "text": text, "count": len(out),
            "verdict": f"{len(out)} رسالة جاهزة للتصدير"}


def import_conversation(payload) -> dict:
    """استيراد محادثة من JSON أو نص، مع رفض المشوه والمكرر."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "الملف مش JSON صالح — الاستيراد موقوف"}
    if not isinstance(payload, dict):
        return {"ok": False, "verdict": "شكل الملف غلط"}
    version = payload.get("version")
    try:
        v = int(version)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الملف بلا رقم نسخة — ما نستوردش على العمياني"}
    if v > VERSION:
        return {"ok": False, "blocked": True,
                "verdict": f"الملف بنسخة {v} وأنا بفهم نسخة {VERSION} — حدّث التطبيق الأول"}
    rows = payload.get("messages")
    if not isinstance(rows, list) or not rows:
        return {"ok": False, "verdict": "مفيش رسائل في الملف"}
    clean, seen = [], set()
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            return {"ok": False, "verdict": f"الرسالة {i + 1} شكلها غلط"}
        text = _w(r.get("text"))
        if not text:
            return {"ok": False, "verdict": f"الرسالة {i + 1} فاضية"}
        key = (_w(r.get("from")), text, _w(r.get("at")))
        if key in seen:
            continue
        seen.add(key)
        clean.append({"from": key[0] or "غير معروف", "text": text, "at": key[2]})
    return {"ok": True, "messages": clean, "count": len(clean),
            "skipped": len(rows) - len(clean),
            "verdict": f"اتستورد {len(clean)} رسالة" + (f" و{len(rows) - len(clean)} مكررة اتجاهلت"
                                                       if len(rows) != len(clean) else "")}


def merge_conversations(existing, incoming) -> dict:
    """دمج محادثة مستوردة مع الموجودة بلا تكرار."""
    ex = [r for r in (existing or []) if isinstance(r, dict)]
    inc = import_conversation({"version": VERSION, "messages": incoming or []})
    if not inc["ok"]:
        return inc
    keys = {(_w(r.get("from")), _w(r.get("text")), _w(r.get("at"))) for r in ex}
    added = []
    for r in inc["messages"]:
        key = (r["from"], r["text"], r["at"])
        if key not in keys:
            keys.add(key)
            added.append(r)
    return {"ok": True, "messages": ex + added, "added": len(added),
            "verdict": f"اتضاف {len(added)} رسالة للمحادثة الحالية"}


def to_plain_text(messages) -> dict:
    """نسخة نصية بسيطة تُقرأ على أي جهاز."""
    rows = [r for r in (messages or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش رسائل"}
    lines = []
    for r in rows:
        who = _w(r.get("from")) or "غير معروف"
        at = _w(r.get("at"))
        lines.append(f"[{at}] {who}: {_w(r.get('text'))}" if at else f"{who}: {_w(r.get('text'))}")
    return {"ok": True, "text": "\n".join(lines), "count": len(lines),
            "verdict": f"{len(lines)} سطر نص عادي"}
