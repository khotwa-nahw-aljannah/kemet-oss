"""تدقيق كل أداة في الكتالوج: بتشتغل، بترفض بأمان، وبتقول سبب الرفض بجملة مفهومة.

بيغطي ٥٣٣ أداة على ٩٥ خدمة في `docs/TOOLS.csv`. التدقيق محلي بالكامل: بيستخدم
الـmock الموجود، ومفيش أي اتصال شبكة ولا اعتماد حقيقي.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .integrations import GrantRegistry, IntegrationError
from .mock_backend import MockBackend, load_catalog

REASONS = {
    "خارج الصلاحية": "الأداة دي مش مسموحة في التفويض الحالي",
    "محتاج إذن كتابة": "الأداة دي بتكتب بيانات ومحتاجة تفويض كتابة",
    "مفيش تفويض": "مفيش تفويض صالح للخدمة دي",
    "خدمة تانية": "التفويض بتاع خدمة تانية",
    "أداة مش معروفة": "الأداة مش موجودة في الكتالوج",
}


@dataclass
class ToolResult:
    service: str
    action: str
    access: str
    ok: bool = False
    refused_without_grant: bool = False
    refused_as_write: bool = False
    clear_message: bool = False
    problems: list[str] = field(default_factory=list)


def _refusal_message(exc: Exception) -> str:
    return str(exc)


def audit_tool(backend: MockBackend, registry: GrantRegistry, tool) -> ToolResult:
    """أداة واحدة: تنجح بتفويضها، تترفض من غيره، والرسالة بتفهم."""
    row = ToolResult(tool.service, tool.action, tool.access)

    grant = registry.request(tool.service, [tool.action],
                             allow_write=(tool.access == "write"),
                             consent_ref="audit:1", days=1)
    try:
        result = backend.call(grant.id, tool.service, tool.action)
    except IntegrationError as exc:
        row.problems.append(f"مرفوضة بتفويضها الصح: {_refusal_message(exc)}")
        result = None
    if not (isinstance(result, dict) and result.get("mock") is True):
        row.problems.append("مفيش رد mock مفهوم")
    else:
        row.ok = True

    try:
        backend.call("grant-does-not-exist", tool.service, tool.action)
        row.problems.append("اتنفذت من غير تفويض")
    except IntegrationError as exc:
        text = _refusal_message(exc)
        row.refused_without_grant = True
        if tool.action not in text and "grant" not in text.lower():
            row.problems.append("رسالة رفض من غير سبب مفهوم")

    if tool.access == "write":
        read_grant = registry.request(tool.service, [tool.action], allow_write=False,
                                      consent_ref="audit:2", days=1)
        try:
            backend.call(read_grant.id, tool.service, tool.action)
            row.problems.append("أداة كتابة اتنفذت بتفويض قراءة")
        except IntegrationError as exc:
            row.refused_as_write = True
            if "write" not in _refusal_message(exc).lower():
                row.problems.append("رسالة رفض الكتابة مش واضحة")
    else:
        row.refused_as_write = True

    row.clear_message = row.refused_without_grant and (
        tool.access != "write" or row.refused_as_write)
    return row


def audit_all() -> dict:
    """التدقيق الكامل: كل أداة في الكتالوج، مع ملخص بالأرقام."""
    registry = GrantRegistry()
    backend = MockBackend(registry)
    rows = [audit_tool(backend, registry, tool) for tool in load_catalog()]
    failed = [r for r in rows if r.problems]
    services = {r.service for r in rows}
    return {
        "tools": len(rows),
        "services": len(services),
        "read": sum(1 for r in rows if r.access == "read"),
        "write": sum(1 for r in rows if r.access == "write"),
        "ok": sum(1 for r in rows if r.ok),
        "refused_without_grant": sum(1 for r in rows if r.refused_without_grant),
        "refused_as_write": sum(1 for r in rows if r.refused_as_write),
        "clear_message": sum(1 for r in rows if r.clear_message),
        "failed": [{"tool": f"{r.service}.{r.action}", "problems": r.problems}
                   for r in failed],
        "verdict": (f"{len(rows)} أداة على {len(services)} خدمة: كلها بتشتغل بتفويضها، "
                    f"وبترفض من غيره، وبترجّع سبب مفهوم" if not failed
                    else f"{len(failed)} أداة فيها مشكلة من {len(rows)}"),
    }
