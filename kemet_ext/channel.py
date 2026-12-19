"""رسالة من قناة → رد واحد: حراسة، هوية، رد، وبعدها مفيش نص محفوظ.

ده اللي بيتنادى من الـwebhook: التحديث بيدخل هنا، والرد بيطلع من هنا.
الترتيب مقصود: الهوية الأول (عشان الحد اليومي يتحسب لشخص واحد مش لتحديث)،
وبعدين الحراسة (تكرار/قايمة/سقف/مفتاح إيقاف)، وبعدين الرد.
واللي بيترمي بيترمي **بسكوت** مع سبب داخلي، مش برد للمستخدم.
"""
from __future__ import annotations

import hmac
from dataclasses import dataclass, field

from . import entry, textsafe
from . import identity
from .identity import IdentityError, IdentityMap
from .webhook_guard import Guard


def secret_ok(provided: str, expected: str) -> bool:
    """مقارنة بوقت ثابت: تليجرام بيبعت السرّ في هيدر، ومفيش قبول بدون سرّ."""
    if not expected:
        return False
    return hmac.compare_digest((provided or "").encode("utf-8"),
                               expected.encode("utf-8"))


@dataclass
class Inbound:
    channel: str
    channel_id: str
    update_id: str
    text: str
    secret: str = ""           # قيمة هيدر التليجرام اللي وصلت


@dataclass
class Outbound:
    text: str = ""
    source: str = "none"
    capability: str = ""
    artifact: bytes = b""
    mime: str = ""
    person_id: str = ""
    dropped: str = ""          # سبب داخلي — مش بيتبعت لأي حد
    chunks: list[str] = field(default_factory=list)   # الرد الطويل مقسّم

    @property
    def sendable(self) -> bool:
        return not self.dropped and bool(self.text or self.artifact)


class Pipeline:
    def __init__(self, *, guard: Guard, identity: IdentityMap | None = None,
                 store=None, book=None, model=None, store_for=None,
                 secret: str = "", search=None, stream=None, settings=None,
                 tutor_store=None, tutor_store_for=None) -> None:
        self.guard = guard
        self.identity = identity or IdentityMap()
        self.store = store
        self.book = book
        self.model = model
        self.store_for = store_for      # callable(person_id) -> مخزن خاص بالشخص
        self.tutor_store = tutor_store
        self.tutor_store_for = tutor_store_for  # callable(person_id) -> تقدّم الدروس
        self.secret = secret            # سرّ الwebhook؛ لو مضبوط مفيش قبول بدونه
        self.search = search            # دالة بحث بترجّع websearch.Outcome
        self.stream = stream            # stream(prompt, on_delta) للرد المتدفق
        self.settings = settings        # إعدادات كل شخص: اللغة والمظهر

    async def handle_async(self, msg: Inbound, *, on_delta=None) -> Outbound:
        """نسخة غير حاجبة للخادم غير المتزامن: نفس المسار بالكامل."""
        import asyncio

        return await asyncio.to_thread(lambda: self.handle(msg, on_delta=on_delta))

    def handle(self, msg: Inbound, *, on_delta=None) -> Outbound:
        if self.secret and not secret_ok(msg.secret, self.secret):
            return Outbound(dropped="no_secret")
        if not (msg.text or "").strip():
            return Outbound(dropped="فاضي")

        try:
            person_id = identity.person_id_for(msg.channel, msg.channel_id)
        except IdentityError as exc:
            return Outbound(dropped=f"هوية: {exc}")

        # الحراسة قبل أي تسجيل: المعرّف الغريب مايتحطّش في الذاكرة أصلًا.
        decision = self.guard.accept(msg.update_id, person_id)
        if not decision.allowed:
            return Outbound(dropped=decision.reason, person_id=person_id)

        try:
            ident = self.identity.resolve(msg.channel, msg.channel_id)
        except IdentityError as exc:
            self.guard.finish(msg.update_id, ok=False)
            return Outbound(dropped=f"هوية: {exc}")

        store = self.store_for(ident.person_id) if self.store_for else self.store
        tutor_store = (self.tutor_store_for(ident.person_id)
                       if self.tutor_store_for else self.tutor_store)
        language = (self.settings.language(ident.person_id)
                    if self.settings is not None else "ar")
        try:
            answer = entry.respond(msg.text, store=store, book=self.book,
                                   model=self.model, search=self.search,
                                   stream=self.stream, on_delta=on_delta,
                                   language=language, settings=self.settings,
                                   person_id=ident.person_id, tutor_store=tutor_store)
        except Exception as exc:  # noqa: BLE001 — رسالة مش بتضيع بصمت
            self.guard.finish(msg.update_id, ok=False)
            return Outbound(dropped=f"عطل: {type(exc).__name__}", person_id=ident.person_id)
        self.guard.finish(msg.update_id, ok=True)
        return Outbound(text=answer.text, source=answer.source,
                        capability=answer.capability, artifact=answer.artifact,
                        mime=answer.mime, person_id=ident.person_id,
                        chunks=textsafe.split_long(answer.text))
