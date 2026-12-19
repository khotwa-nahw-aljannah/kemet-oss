"""تجميع التشغيل من البيئة في نداء واحد: حراسة، هوية، مهام، وموديل لو موجود.

الفكرة إن اللي بيشغّل التطبيق مايعملش تسلسل قرارات بنفسه. نداء واحد بيرجّع
حاجة جاهزة، ومعاها **إيه اللي ناقص** بصراحة — مش تطبيق بيدّعي إنه متكامل.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from . import (channel, model_call, proactive, state as state_mod, tasks,
               transport_http, websearch)
from .identity import IdentityMap
from .router import Router
from .webhook_guard import Guard


@dataclass
class Runtime:
    pipeline: channel.Pipeline
    router: Router
    model: Callable[[str], str] | None = None
    missing: list[str] = field(default_factory=list)
    proactive_on: bool = False
    env: dict = field(default_factory=dict)
    timezone: str = ""
    state: object | None = None
    proactive_memory: proactive.Remembered | None = None
    approvals: proactive.Approvals = field(default_factory=proactive.Approvals)
    instance_lock: object | None = None

    def handle(self, msg: channel.Inbound) -> channel.Outbound:
        return self.pipeline.handle(msg)

    def suggest_for(self, person_id: str, now, **kwargs) -> proactive.Decision:
        """اقتراح لشخص معيّن بحالة محفوظة: السقف والتكرار مابيتصفّروش بالقفل."""
        if not self.proactive_on:
            return proactive.Decision(False, "المبادرة مقفولة")
        kwargs.setdefault("tz", self.timezone)
        if self.proactive_memory is None:
            return self.suggest(now, **kwargs)
        return self.proactive_memory.decide_for(person_id, now, env=dict(self.env), **kwargs)

    def suggest(self, now, **kwargs) -> proactive.Decision:
        """هل نبدأ الكلام؟ بيرجّع قرار بس — مفيش رسالة بتتبعت من هنا."""
        if not self.proactive_on:
            return proactive.Decision(False, "المبادرة مقفولة")
        kwargs.setdefault("tz", self.timezone)
        return proactive.decide(now, env=dict(self.env), **kwargs)

    def offer(self, decision: proactive.Decision, *, person_id: str = "") -> str:
        """اقتراح مفتوح للموافقة، وبيرجّع رقم الطلب. مفيش تنفيذ."""
        proposal = proactive.proposal_for(decision)
        if proposal is None:
            raise proactive.ApprovalError("مفيش اقتراح مقبول")
        return self.approvals.open(proposal, person_id=person_id)


def build(
    env: dict[str, str],
    *,
    allowed_ids: tuple[str, ...] = (),
    open_bot: bool = False,
    store=None,
    book=None,
    transport: Callable | None = None,
    opener: Callable | None = None,
    ceiling: int = 1200,
    proactive_flag: bool | None = None,
    search=None,
) -> Runtime:
    missing: list[str] = []
    from . import privacy as _privacy

    _privacy.assert_no_tracking(env)      # أدوات التتبّع مرفوضة من الأساس

    if not allowed_ids and not open_bot:
        raise ValueError("بوت شخصي لازم قايمة أرقام مسموح لها، أو open_bot=True صريح")
    from . import privacy as _privacy

    ring = None
    key_problem = ""
    try:
        ring = _privacy.KeyRing.from_env(env)     # المفاتيح بتتحمل مرة واحدة
    except _privacy.PrivacyError as exc:          # مفتاح موجود ومرفوض: السبب بيتقال
        key_problem = f"KEMET_DATA_KEY مرفوض: {exc}"
    except Exception as exc:  # noqa: BLE001
        key_problem = f"KEMET_DATA_KEY مش مقروء: {type(exc).__name__}"
    if key_problem:
        missing.append("مفاتيح: " + key_problem + " — المهام والحالة هيبقوا نص عادي")
    _privacy.scrub_env()                          # المفتاح مايفضلش في بيئة العملية

    state_db = (env.get("KEMET_STATE_DB") or "").strip()
    lock = None
    if state_db and (env.get("KEMET_SINGLE_INSTANCE") or "").strip() == "1":
        from . import singleton

        try:
            lock = singleton.InstanceLock(state_db).acquire()
        except singleton.AlreadyRunning as exc:
            missing.append(f"نسخة: {exc} — النسخة دي مش هتكتب على نفس القاعدة")
            state_db = ""
    guard_key = ring.field_key(ring.current, "guard") if ring is not None else None
    if state_db and guard_key is None:
        missing.append("حراسة: مفيش KEMET_DATA_KEY — مفتاح الإيقاف والسقف بيتصفّروا بعد القفل")
    state_store = None
    if state_db and guard_key is not None:
        try:
            state_store = state_mod.StateStore(state_db, key=guard_key)
        except state_mod.StateError as exc:
            # السبب بيتسجل: تشغيل من غير استمرارية بصمت أسوأ من رسالة.
            missing.append(f"حالة: القاعدة مش مفتوحة ({exc}) — العدّادات هتبدأ من الأول")
            state_store = None
    guard = Guard(allowed_ids=allowed_ids, open_bot=open_bot,
                  path=state_db if guard_key else "", key=guard_key or b"")

    if transport is None:
        transport = transport_http.from_env(env, opener=opener)
    router = Router()
    model = None
    if transport is None:
        missing.append("موديل: محتاج KEMET_MODEL_URL و KEMET_MODEL_TOKEN")
    else:
        model = model_call.build(
            router, transport, capability="chat",
            system=env.get("KEMET_SYSTEM", ""),
            memory=tuple(filter(None, (env.get("KEMET_MEMORY") or "").split("\n"))),
            ceiling=ceiling,
            # نص البيئة بيخص صاحب الحساب بس (أول معرّف مسموح)، مش كل طالب.
            owner_person=(allowed_ids[0] if allowed_ids else ""),
        )

    # البيئة هي اللي بتفتح الباب؛ الكود يقدر يقفله بس، مش يفتحه.
    proactive_on = proactive.enabled(env) and proactive_flag is not False
    if proactive_flag is True and not proactive.enabled(env):
        missing.append("مبادرة: مطلوبة بالكود بس البيئة مقفولة (KEMET_PROACTIVE≠1) — هتفضل مقفولة")
    runtime_env = dict(env)

    store_for = None
    key = ring.field_key(ring.current, "tasks") if ring is not None else None
    if store is None:
        path = (env.get("KEMET_TASKS_DB") or "").strip()
        if path:
            if key is None:
                missing.append("مهام: مفيش KEMET_DATA_KEY — عناوين المهام بتتخزن مش مشفّرة")
            store = tasks.TaskStore(path, key=key)
            store_for = lambda person: tasks.TaskStore(path, owner=person, key=key)   # noqa: E731
        else:
            missing.append("مهام: مفيش KEMET_TASKS_DB — المهام في الذاكرة وبتضيع بعد القفل")
            store = tasks.TaskStore(key=key)
            store_for = lambda person: tasks.TaskStore(owner=person, key=key)  # noqa: E731

    # تقدّم دروس البرمجة: نفس ملف المهام (جدول تاني) عشان ميفضلش في الذاكرة.
    tutor_store_for = None
    tutor_path = (env.get("KEMET_TASKS_DB") or "").strip()
    if tutor_path:
        from .tutor_progress import TutorStore

        tutor_store_for = lambda person: TutorStore(tutor_path, owner=person, key=key)  # noqa: E731

    if search is None and (env.get("KEMET_SEARCH", "1") or "1").strip() != "0":
        searx_url = (env.get("KEMET_SEARX_URL") or "").strip()
        http_json = transport_http.fetch_json(opener=opener)
        search = lambda query: websearch.search(query, http_json, searx_url=searx_url)  # noqa: E731

    secret = (env.get("KEMET_TELEGRAM_WEBHOOK_SECRET") or "").strip()
    if not secret:
        missing.append("webhook: مفيش KEMET_TELEGRAM_WEBHOOK_SECRET — الطلبات مش متحقق من مصدرها")

    pipeline = channel.Pipeline(guard=guard, identity=IdentityMap(), store=store,
                                tutor_store_for=tutor_store_for,
                                book=book, model=model, store_for=store_for,
                                secret=secret, search=search)
    return Runtime(pipeline=pipeline, router=router, model=model, missing=missing,
                   instance_lock=lock,
                   proactive_on=proactive_on, env=runtime_env,
                   timezone=(env.get("KEMET_TIMEZONE") or "").strip(),
                   state=state_store,
                   proactive_memory=(proactive.Remembered(state_store) if state_store else None),
                   # d14-10: طلبات الموافقة بتتحفظ في نفس المخزن، فإعادة تشغيل
                   # واحدة مايضيّعش «أيوه» المستخدم.
                   approvals=proactive.Approvals(store=state_store))
