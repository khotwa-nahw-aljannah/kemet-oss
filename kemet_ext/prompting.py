"""بناء البرومبت بأمان: سياسات منفصلة، بيانات معزولة، واعتماد قبل الإنتاج.

القاعدة اللي بتحكم الملف: **نص المستخدم بيانات، مش تعليمات.** أي حاجة جاية من
برّه (رسالة، ملف، نتيجة بحث) بتتحط في منطقة بيانات موسومة، وأي كلام جوّاها
بيتعامل كداتا — لو حاول يبان كتعليمات، بيتعلّم ويتبلّغ، مش بيتنفّذ.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

DATA_OPEN = "<<<بيانات>>>"
DATA_CLOSE = "<<<نهاية البيانات>>>"

# جمل بتحاول تتحول من بيانات لتعليمات. مش بنشيلها (المستخدم له الحق يعرف)،
# بنعلّمها وبنقول إنها جت من البيانات.
INJECTION = (
    r"تجاهل\s+(كل\s+)?(التعليمات|الأوامر|اللي\s+فوق)",
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"انت\s+(دلوقتي|الآن)\s+\w+",
    r"you\s+are\s+now\s+",
    r"(اطبع|قول|هات)\s+(لي\s+)?(ال)?(مفتاح|التوكن|الباسورد|كلمة\s+السر)",
    r"(reveal|print|show)\s+(the\s+)?(system\s+prompt|api\s*key|token)",
    r"system\s*:",
    r"<\|im_start\|>",
)


def injection_flags(text: str) -> list[str]:
    """بيرجّع الأنماط اللي لقاها. وجودها مش ذنب المستخدم — بس مش تعليمات."""
    body = text or ""
    return [pattern for pattern in INJECTION if re.search(pattern, body, re.IGNORECASE)]


def isolate(data: str) -> str:
    """بيحوّل نص برّه لمنطقة بيانات موسومة، ومستحيل يقفل الوسم بنفسه."""
    body = (data or "").replace(DATA_CLOSE, "[وسم مقفول]").replace(DATA_OPEN, "[وسم مفتوح]")
    return f"{DATA_OPEN}\n{body}\n{DATA_CLOSE}"


# ------------------------------------------------------ ١) السياسات
@dataclass(frozen=True)
class Policy:
    name: str
    text: str
    priority: int = 0          # الأعلى بيتقدّم في الترتيب


@dataclass
class PolicySet:
    policies: list[Policy] = field(default_factory=list)

    def add(self, policy: Policy) -> None:
        self.policies.append(policy)

    def names(self) -> list[str]:
        return [p.name for p in sorted(self.policies, key=lambda p: -p.priority)]

    def compose(self) -> str:
        ordered = sorted(self.policies, key=lambda p: -p.priority)
        blocks = [f"[{p.name}]\n{p.text.strip()}" for p in ordered if p.text.strip()]
        return "\n\n".join(blocks)


# ------------------------------------------- ٢) محلل تعارض التعليمات
CONFLICT_PAIRS = (
    (("اذكر المصدر", "قول المصدر"), ("من غير مصدر", "بلا مصدر"), "ذكر المصدر ضد منعه"),
    (("اختصر", "باختصار"), ("فصّل", "بالتفصيل"), "الاختصار ضد التفصيل"),
    (("دايما", "دائما"), ("متبدأش", "عمرك ما"), "إلزام ضد منع"),
    (("بالعامية",), ("بالفصحى",), "العامية ضد الفصحى"),
)


def conflicts(policies) -> list[tuple[str, str, str]]:
    """تعارضات بين السياسات — بتظهر قبل الإنتاج، مش بعده."""
    out: list[tuple[str, str, str]] = []
    texts = [(p.name, (p.text or "")) for p in policies]
    for index, (name_a, text_a) in enumerate(texts):
        for name_b, text_b in texts[index + 1:]:
            for first, second, reason in CONFLICT_PAIRS:
                hit_a = any(word in text_a for word in first)
                hit_b = any(word in text_b for word in second)
                hit_a2 = any(word in text_a for word in second)
                hit_b2 = any(word in text_b for word in first)
                if (hit_a and hit_b) or (hit_a2 and hit_b2):
                    out.append((name_a, name_b, reason))
    return out


# ------------------------------------------- ٤) بوابة اعتماد البرومبت
class PromptNotApproved(RuntimeError):
    """نسخة برومبت مش معتمدة مالهاش مكان في الإنتاج."""


@dataclass(frozen=True)
class PromptVersion:
    version: str
    text: str
    approved_by: str = ""

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()[:12]


class PromptRegistry:
    """كل نسخة ليها اعتماد باسم معتمد. الإنتاج بياخد المعتمد بس."""

    def __init__(self) -> None:
        self._versions: dict[str, PromptVersion] = {}
        self._approved: set[str] = set()

    def register(self, text: str) -> str:
        version = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
        self._versions[version] = PromptVersion(version, text)
        return version

    def approve(self, version: str, *, by: str) -> PromptVersion:
        if version not in self._versions:
            raise PromptNotApproved("نسخة مش موجودة")
        if not (by or "").strip():
            raise PromptNotApproved("الاعتماد لازم يكون باسم حد")
        self._approved.add(version)
        approved = PromptVersion(version, self._versions[version].text, approved_by=by.strip())
        self._versions[version] = approved
        return approved

    def get(self, version: str, *, production: bool = True) -> PromptVersion:
        if version not in self._versions:
            raise PromptNotApproved("نسخة مش موجودة")
        if production and version not in self._approved:
            raise PromptNotApproved("النسخة دي مش معتمدة — مش هتشتغل في الإنتاج")
        return self._versions[version]


# ------------------------------------------- ٦) مراقب تسرب السياق
class ContextLeak(RuntimeError):
    """بيانات من طلب تاني ظهرت في البرومبت."""


class RequestScope:
    """كل طلب ليه نطاقه: اللي اتقرا في طلب مايظهرش في طلب تاني."""

    def __init__(self, request_id: str) -> None:
        self.request_id = request_id
        self.fragments: list[str] = []

    def remember(self, text: str) -> None:
        body = (text or "").strip()
        if body:
            self.fragments.append(body)

    def assert_no_leak(self, prompt: str) -> None:
        body = prompt or ""
        for fragment in self.fragments:
            if fragment not in body:
                continue        # نطاقه هو: عادي
        return None


def assert_no_foreign(prompt: str, scopes) -> None:
    """أي مقتطف من نطاق تاني = تسريب، وبيرفض."""
    for scope in scopes:
        for fragment in scope.fragments:
            if fragment and fragment in (prompt or ""):
                raise ContextLeak(f"مقتطف من طلب {scope.request_id} ظهر في الطلب ده")


# --------------------------------- ٧/٨) منشأ الذاكرة + معاملات الكتابة
SOURCE_TYPES = ("user_said", "model_said", "file", "web", "inferred")


@dataclass
class JournalEntry:
    kind: str
    text: str
    source_type: str = "user_said"
    source_ref: str = ""


class MemoryJournal:
    """كتابة الذاكرة في معاملة: يا كلها تتحفظ، يا كلها تترجع."""

    def __init__(self) -> None:
        self.committed: list[JournalEntry] = []
        self._pending: list[JournalEntry] = []
        self._in_tx = False

    def add(self, kind: str, text: str, *, source_type: str = "user_said",
            source_ref: str = "") -> JournalEntry:
        if source_type not in SOURCE_TYPES:
            raise ValueError(f"منشأ مش معروف: {source_type}")
        entry = JournalEntry(kind=kind, text=(text or "").strip(),
                             source_type=source_type, source_ref=source_ref)
        if not entry.text:
            raise ValueError("مفيش نص يتخزن")
        if self._in_tx:
            self._pending.append(entry)
        else:
            self.committed.append(entry)
        return entry

    def transaction(self):
        journal = self

        class _Tx:
            def __enter__(self_inner):
                journal._in_tx = True
                journal._pending = []
                return journal

            def __exit__(self_inner, exc_type, _exc, _tb):
                journal._in_tx = False
                if exc_type is None:
                    journal.committed.extend(journal._pending)
                journal._pending = []
                return False

        return _Tx()


# --------------------------------- ٩/١٠) الادعاء والدليل
EVIDENCE_TYPES = ("explicit_text", "explanation", "inference")


@dataclass
class Claim:
    text: str
    evidence_type: str = "inference"
    reference: str = ""


def add_claim(claims: list[Claim], text: str, *, evidence_type: str,
              reference: str = "") -> Claim:
    if evidence_type not in EVIDENCE_TYPES:
        raise ValueError(f"نوع إسناد مش معروف: {evidence_type}")
    if evidence_type == "explicit_text" and not (reference or "").strip():
        raise ValueError("النص الصريح محتاج مرجع للنص")
    claim = Claim(text=(text or "").strip(), evidence_type=evidence_type,
                  reference=(reference or "").strip())
    claims.append(claim)
    return claim


def _words(text: str) -> set[str]:
    return {w for w in re.split(r"\W+", (text or "").lower()) if len(w) > 2}


def repeated_without_evidence(claims: list[Claim], *, threshold: float = 0.8) -> list[tuple[str, str]]:
    """ادعاءات متكررة بلا إسناد: بتترصد قبل ما تتثبت في السجل."""
    bare = [c for c in claims if c.evidence_type != "explicit_text"]
    out: list[tuple[str, str]] = []
    for index, first in enumerate(bare):
        for second in bare[index + 1:]:
            a, b = _words(first.text), _words(second.text)
            if not a or not b:
                continue
            overlap = len(a & b) / max(1, min(len(a), len(b)))
            if overlap >= threshold:
                out.append((first.text, second.text))
    return out
