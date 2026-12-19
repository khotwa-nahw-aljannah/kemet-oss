"""ذاكرة خاصة على الجهاز: «يتحفظ عندي أنا بس».

الفرق بينها وبين ذاكرة السيرفر (`app.brain.assistant_memory`):

- ذاكرة السيرفر: مسطحة في Postgres، السيرفر بيقراها عشان يجاوب. مفيدة،
  ومكشوفة للسيرفر — وده مكتوب صريح مش مخفي.
- الذاكرة الخاصة (هنا): بتتقفل جوه خزنة الجهاز (`kemet_ext.localstore`)
  بمفتاح مشتق من عبارة استرداد. السيرفر بيشيل صندوق مقفول بس، ومفيش في
  كوده مسار يفتحه. يعني «السيرفر مايقدرش يقرا بياناتي» بتتحقق هنا بالظبط،
  ومش بتتحقق لصفوف السيرفر.

الحد: الذاكرة دي مش بتستخدم في رد السيرفر وقت ما الجهاز مقفول. السيرفر
مايقدرش يقراها، وده الثمن المقصود.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from . import localstore

PREFIX = "private:memory:"
MAX_ITEM_CHARS = 2000


class PrivateMemoryError(RuntimeError):
    """رفض مقصود: خزنة مقفولة، أو بند فاضي."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _tokens(value: str) -> list[str]:
    return [word for word in re.split(r"\W+", _clean(value)) if len(word) >= 3]


def remember(
    vault: localstore.Vault,
    text: str,
    *,
    source: str = "",
    tags: tuple[str, ...] = (),
) -> dict[str, Any]:
    """بيضيف بند للذاكرة الخاصة، ويتقفل جوه الخزنة قبل أي حفظ."""
    body = _clean(text)
    if not body:
        raise PrivateMemoryError("مفيش نص يتخزن")
    if len(body) > MAX_ITEM_CHARS:
        raise PrivateMemoryError(f"البند أطول من {MAX_ITEM_CHARS} حرف")
    item_id = uuid.uuid4().hex[:12]
    value = json.dumps(
        {"text": body, "source": _clean(source), "tags": list(tags), "at": _now()},
        ensure_ascii=False,
    )
    vault.put(f"{PREFIX}{item_id}", value)
    return {"id": item_id, "text": body, "sealed": True}


def items(vault: localstore.Vault) -> list[dict[str, Any]]:
    """كل البنود الخاصة، بعد فك الخزنة على الجهاز."""
    out: list[dict[str, Any]] = []
    for name in vault.names():
        if not name.startswith(PREFIX):
            continue
        raw = vault.get(name)
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        out.append({"id": name[len(PREFIX):], **data})
    out.sort(key=lambda item: str(item.get("at", "")), reverse=True)
    return out


def recall(vault: localstore.Vault, query: str = "", limit: int = 5) -> list[dict[str, Any]]:
    """أقرب البنود لسؤال. مطابقة كلمات على الجهاز؛ مفيش بحث على السيرفر."""
    words = _tokens(query)
    ranked: list[tuple[int, dict[str, Any]]] = []
    for item in items(vault):
        if not words:
            ranked.append((0, item))
            continue
        text = str(item.get("text", ""))
        score = sum(1 for word in words if word in text)
        if score:
            ranked.append((score, item))
    ranked.sort(key=lambda pair: (-pair[0], str(pair[1].get("at", ""))), reverse=False)
    return [item for _, item in ranked[: max(1, int(limit))]]


def context_block(vault: localstore.Vault, query: str = "", limit: int = 5) -> str:
    """بلوك بيتحط في الطلب للدور ده بس — من الجهاز، مش من السيرفر."""
    found = recall(vault, query, limit=limit)
    if not found:
        return ""
    lines = ["حاجات من ذاكرتك الخاصة (من جهازك، السيرفر مش شايفها):"]
    lines += [f"- {item['text']}" for item in found]
    return "\n".join(lines)


def forget(vault: localstore.Vault, needle: str) -> int:
    """مسح البنود اللي فيها النص. الحذف بيحط شاهد عشان مايرجعش من جهاز تاني."""
    body = _clean(needle)
    if not body:
        return 0
    removed = 0
    for item in items(vault):
        if body in str(item.get("text", "")):
            vault.delete(f"{PREFIX}{item['id']}")
            removed += 1
    return removed


def limits() -> dict[str, str]:
    return {
        "where": "البنود مشفّرة جوه خزنة الجهاز، ومفتاحها من عبارة استرداد.",
        "server": "السيرفر بيشيل صندوق مقفول؛ مايقدرش يقرا ولا يفك.",
        "devices": "كل جهاز بيدخل بنفس العبارة بيشوف نفس البنود.",
        "offline": "والجهاز مقفول السيرفر مايقدرش يستخدم البنود دي في الرد.",
        "lost_passphrase": "ضياع العبارة = ضياع البنود، مفيش استرجاع.",
    }
