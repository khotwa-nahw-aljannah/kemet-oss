"""المبادرة: إن كيميت يبدأ الكلام بنفسه — **مقفولة** لحد ما صاحب الحساب يفتحها.

الوحدة دي جاهزة ومختبرة، بس بابها مقفول: `enabled()` بترجّع False إلا لو
`KEMET_PROACTIVE=1` اتحط بإرادة صاحب الحساب. مفيش رسالة بتخرج من هنا
من غير ما الباب يتفتح صريح.

الضوابط مش زينة: ساعات هدوء، فاصل بين الرسايل، سقف يومي، ومفيش تكرار
لنفس الكلام. والسبب في كل قرار مكتوب، عشان لو حد سأل «ليه سكتت؟»
يكون في جواب، مش تخمين.
"""
from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

FLAG = "KEMET_PROACTIVE"


@dataclass(frozen=True)
class Policy:
    quiet_start: int = 22          # من ١٠ بالليل
    quiet_end: int = 8             # لحد ٨ الصبح
    max_per_day: int = 1
    min_gap_minutes: int = 180
    min_idle_minutes: int = 90     # مفيش كلام من المستخدم قبل كده


DEFAULT_POLICY = Policy()


@dataclass(frozen=True)
class Candidate:
    """حاجة تستاهل تبدأ الكلام بسببها."""
    kind: str                       # task_due | study_slot | reminder
    text: str
    due_at: datetime | None = None
    key: str = ""


@dataclass(frozen=True)
class Decision:
    send: bool
    reason: str
    candidate: Candidate | None = None
    text: str = ""


def enabled(env: dict[str, str] | None = None) -> bool:
    """الباب مقفول افتراضيًا. أي حاجة غير «1» معناها مقفول."""
    env = dict(env or {})
    return str(env.get(FLAG, "")).strip() == "1"


def in_quiet_hours(moment: datetime, policy: Policy = DEFAULT_POLICY,
                   tz: str = "") -> bool:
    """الهدوء بتوقيت صاحب الحساب، مش بتوقيت الخادم."""
    if tz:
        try:
            from zoneinfo import ZoneInfo

            moment = moment.astimezone(ZoneInfo(tz))
        except Exception:  # noqa: BLE001 — منطقة مش معروفة: منخليش التوقيت يخرّب
            pass
    hour = moment.hour
    if policy.quiet_start <= policy.quiet_end:
        return policy.quiet_start <= hour < policy.quiet_end
    return hour >= policy.quiet_start or hour < policy.quiet_end


def _pick(candidates, moment: datetime) -> Candidate | None:
    """المستحق بس، والأقدم استحقاقًا الأول.

    d14-16: قبل الإصلاح كان أول واحد في ترتيب المستدعي، فمش الأهم ولا الأقدم.
    الترتيب: الأقدم ميعادًا، وبعدين الأثقل نوعًا (task_due قبل reminder)،
    وبعدين المفتاح عشان الترتيب يبقى ثابت.
    """
    due = [c for c in candidates
           if c.due_at is not None and c.due_at <= moment]
    if not due:
        return None
    rank = {"task_due": 0, "study_slot": 1, "reminder": 2}
    due.sort(key=lambda c: (c.due_at, rank.get(c.kind, 9), c.key))
    return due[0]


def decide(
    now: datetime,
    *,
    candidates=(),
    last_user_message_at: datetime | None = None,
    last_proactive_at: datetime | None = None,
    sent_today: int = 0,
    sent_keys=(),
    policy: Policy = DEFAULT_POLICY,
    env: dict[str, str] | None = None,
    tz: str = "",
) -> Decision:
    """هل نبدأ الكلام دلوقتي؟ والسبب دايمًا مكتوب."""
    if not enabled(env):
        return Decision(False, "المبادرة مقفولة")
    if in_quiet_hours(now, policy, tz):
        return Decision(False, "ساعات هدوء")
    if sent_today >= policy.max_per_day:
        return Decision(False, "وصلنا سقف اليوم")
    if last_proactive_at is not None:
        gap = now - last_proactive_at
        if gap < timedelta(minutes=policy.min_gap_minutes):
            return Decision(False, "قريب من آخر مرة")
    if last_user_message_at is not None:
        idle = now - last_user_message_at
        if idle < timedelta(minutes=policy.min_idle_minutes):
            return Decision(False, "لسه فيه كلام جاي من المستخدم")
    candidate = _pick(list(candidates), now)
    if candidate is None:
        return Decision(False, "مفيش حاجة تستاهل")
    key = candidate.key or f"{candidate.kind}:{candidate.text}"
    if key in set(sent_keys or ()):
        return Decision(False, "قلناها قبل كده")
    return Decision(True, "فيه سبب", candidate=candidate, text=candidate.text)


def opener(candidate: Candidate) -> str:
    """صياغة قصيرة بالعامية، على قد السطر."""
    if candidate.kind == "task_due":
        return f"فاكر «{candidate.text}»؟ وقته جه."
    if candidate.kind == "study_slot":
        return f"وقت المذاكرة — {candidate.text}. نبدأ؟"
    if candidate.kind == "reminder":
        return f"تذكير: {candidate.text}."
    return candidate.text


def candidates_from_tasks(tasks, moment: datetime) -> list[Candidate]:
    """المهام اللي ميعادها جه ولسه مفتوحة."""
    out: list[Candidate] = []
    for task in tasks:
        due = getattr(task, "due", None)
        status = getattr(task, "status", "new")
        if status not in ("new", "active"):
            continue
        parsed = None
        if due:
            try:
                parsed = datetime.fromisoformat(str(due))
            except ValueError:
                parsed = None
        if parsed is not None and parsed.tzinfo is None and moment.tzinfo is not None:
            parsed = parsed.replace(tzinfo=moment.tzinfo)
        out.append(Candidate("task_due", getattr(task, "title", ""), parsed,
                             key=f"task:{getattr(task, 'id', '')}"))
    return out


# --------------------------------------------------------------- الموافقة
class ApprovalError(RuntimeError):
    """محاولة تنفيذ من غير موافقة صريحة."""


@dataclass(frozen=True)
class Proposal:
    """اقتراح جاهز، ومعاه اللي هيتعمل لو وافق — من غير أي تنفيذ."""
    key: str
    text: str
    action: str = ""


class Approvals:
    """كل اقتراح بيتحوّل لطلب موافقة، ومفيش تنفيذ قبل «أيوه» صريحة.

    الرقم عشوائي (مش متتابع) عشان مايتوقّعش، والطلب مربوط بشخص وبميعاد
    انتهاء: «أيوه» متأخرة أو من شخص تاني مش بتنفّذ حاجة.
    """

    def __init__(self, *, ttl_minutes: int = 15, store=None,
                 namespace: str = "approvals") -> None:
        self._pending: dict[str, tuple[Proposal, str, datetime]] = {}
        self._done: set[str] = set()
        self._ttl = timedelta(minutes=ttl_minutes)
        # d14-10: الطلبات بتتحفظ في نفس الـstate store، فإعادة تشغيل واحدة
        # مايضيّعش «أيوه» المستخدم. من غير store بتفضل في الذاكرة (اختبارات).
        self._store = store
        self._namespace = namespace

    def _key(self, request_id: str) -> str:
        return f"{self._namespace}:{request_id}"

    def _save(self, request_id: str, proposal: Proposal, owner: str,
              expires: datetime) -> None:
        if self._store is None:
            return
        try:
            self._store.set(owner, self._key(request_id), {
                "key": proposal.key, "text": proposal.text,
                "action": proposal.action, "expires": expires.isoformat(),
            })
        except Exception as exc:  # noqa: BLE001 — الحفظ مش هيوقف الطلب الحالي
            logger.warning("approval could not be persisted: %s", type(exc).__name__)

    def _load(self, request_id: str, person_id: str):
        if self._store is None:
            return None
        try:
            raw = self._store.get(person_id, self._key(request_id), None)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(raw, dict):
            return None
        try:
            expires = datetime.fromisoformat(str(raw.get("expires")))
        except (TypeError, ValueError):
            return None
        proposal = Proposal(key=str(raw.get("key", "")), text=str(raw.get("text", "")),
                            action=str(raw.get("action", "")))
        return (proposal, person_id, expires)

    def open(self, proposal: Proposal, *, person_id: str = "",
             now: datetime | None = None) -> str:
        # d14-9: طلب من غير صاحب مستحيل القبول (accept بيرفض person_id فاضي)،
        # فبنرفضه من الأول بدل ما نعمل طلب ميت.
        owner = (person_id or "").strip()
        if not owner:
            raise ValueError(
                "طلب الموافقة لازم يكون ليه صاحب — من غير person_id مفيش حد يقدر يقبله"
            )
        request_id = "req-" + secrets.token_urlsafe(9)
        expires = (now or datetime.now()) + self._ttl
        self._pending[request_id] = (proposal, owner, expires)
        self._save(request_id, proposal, owner, expires)
        return request_id

    def pending(self) -> list[tuple[str, Proposal]]:
        return [(rid, item[0]) for rid, item in self._pending.items()]

    def accept(self, request_id: str, *, confirmed: bool, person_id: str = "",
               now: datetime | None = None) -> Proposal:
        if not confirmed:
            raise ApprovalError("الاقتراح محتاج موافقة صريحة — مش هنفذ من نفسنا")
        item = self._pending.get(request_id)
        if item is None:
            # الطلب ممكن يكون اتعمل قبل إعادة التشغيل: بنقراه من المخزن.
            item = self._load(request_id, person_id.strip()) if (person_id or "").strip() else None
        if item is None:
            raise ApprovalError("مفيش طلب بالرقم ده")
        proposal, owner, expires = item
        # مقفول على الفشل: الطلب ليه صاحب، والموافقة لازم تكون منه بنفس الرقم.
        if not (person_id or "").strip():
            raise ApprovalError("الموافقة محتاجة صاحب الطلب نفسه")
        if (owner or "").strip() != person_id.strip():
            raise ApprovalError("الطلب ده مش بتاعك")
        if (now or datetime.now()) >= expires:
            self._pending.pop(request_id, None)
            raise ApprovalError("الطلب انتهت مهلته — اقترح تاني")
        if request_id in self._done:
            raise ApprovalError("الطلب ده اتنفذ قبل كده")
        self._done.add(request_id)
        self._pending.pop(request_id, None)
        if self._store is not None:
            try:
                self._store.set(person_id.strip(), self._key(request_id), None)
            except Exception:  # noqa: BLE001
                pass
        return proposal

    def decline(self, request_id: str) -> None:
        self._pending.pop(request_id, None)


def proposal_for(decision: Decision) -> Proposal | None:
    """اقتراح من قرار «أيوه» بس. مفيش قرار = مفيش كلام."""
    if not decision.send or decision.candidate is None:
        return None
    candidate = decision.candidate
    key = candidate.key or f"{candidate.kind}:{candidate.text}"
    return Proposal(key=key, text=opener(candidate),
                    action=f"{candidate.kind}: {candidate.text}")


# ------------------------------------------------------- الحالة بعد القفل
class StateUnavailable(RuntimeError):
    """الحالة المحفوظة مش مقروءة — مش هنبعت اقتراح من غير ما نعرف السقف."""


class Remembered:
    """يلفّ `decide` بحالة محفوظة: السقف والفاصل ومنع التكرار مابيتصفّروش بالقفل."""

    def __init__(self, store, *, policy: Policy = DEFAULT_POLICY) -> None:
        self.store = store
        self.policy = policy

    def state(self, person: str) -> dict:
        # d14-8: خطأ قراءة واحد مايصفّرش السقف. قبل الإصلاح كان بيرجّع {}،
        # يعني sent_today=0 وsent_keys=[] — اقتراح تاني في نفس اليوم وتكرار.
        try:
            raw = self.store.get(person, "proactive", None) or {}
        except Exception as exc:  # noqa: BLE001
            raise StateUnavailable(type(exc).__name__) from exc
        return {"sent_today": int(raw.get("sent_today", 0)),
                "sent_keys": list(raw.get("sent_keys", [])),
                "last_at": _parse(raw.get("last_at")),
                "day": raw.get("day", "")}

    def decide_for(self, person: str, now: datetime, *, candidates=(),
                   last_user_message_at: datetime | None = None,
                   env: dict[str, str] | None = None, tz: str = "") -> Decision:
        try:
            state = self.state(person)
        except StateUnavailable:
            # مقفول على الفشل: مفيش حالة = مفيش إرسال.
            return Decision(False, "الحالة مش متاحة — مش هبعت اقتراح من غير ما أعرف السقف")
        today = now.date().isoformat()
        sent_today = state["sent_today"] if state["day"] == today else 0
        decision = decide(now, candidates=candidates,
                          last_user_message_at=last_user_message_at,
                          last_proactive_at=state["last_at"],
                          sent_today=sent_today, sent_keys=tuple(state["sent_keys"]),
                          policy=self.policy, env=env, tz=tz)
        # القرار بس. التسجيل بيحصل في record_sent بعد ما الإرسال ينجح فعلًا،
        # عشان إرسال فاشل مايحرقش سقف اليوم ولا يعلّم الاقتراح إنه اتقال.
        return decision

    def record_sent(self, person: str, decision: Decision, now: datetime) -> None:
        """تسجيل إرسال حصل فعلًا. بيتنادى بعد نجاح الإرسال بس."""
        if not decision.send or decision.candidate is None:
            return
        try:
            state = self.state(person)
        except StateUnavailable:
            # الإرسال حصل بالفعل؛ مفيش كتابة حالة، وده بيتسجل في اللوج بدل ما يقع.
            logger.warning("proactive state unreadable; send not recorded")
            return
        today = now.date().isoformat()
        key = decision.candidate.key or f"{decision.candidate.kind}:{decision.candidate.text}"

        def change(current):
            current = current or {}
            same_day = current.get("day") == today
            count = int(current.get("sent_today", 0)) if same_day else 0
            keys = list(current.get("sent_keys", [])) if same_day else []
            return {"day": today, "sent_today": count + 1,
                    "sent_keys": (keys + [key])[-50:], "last_at": now.isoformat()}

        updater = getattr(self.store, "update", None)
        if updater is not None:
            updater(person, "proactive", change)   # قراءة+كتابة في معاملة واحدة
        else:
            self.store.set(person, "proactive", change(state))


def _parse(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
