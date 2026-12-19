"""أهلية الـskills: اللي متغيراته أو جسوره مش موجودة مايشوفهاش الوكيل،
والـSKILL.md المكسور مايضيعش الـskill.

الفكرة: كل skill فولدر فيه `SKILL.md` بفرontmatter بسيط:

    ---
    id: azhari-paper
    title: ورقة أزهري
    description: تجهيز ورقة بحثية على نمط الأزهر
    needs_env: [KEMET_DATA_DIR]
    needs_bridge: [search]
    ---
    تعليمات المهارة…

`load` بيقرا الفولدرات كلها وبيرجّع حتى المكسور (بحالة `broken` وسبب عربي)،
و`visible` بيخفّي اللي متطلباته مش موجودة، و`prompt_block` بيبني السطور اللي
بتتحط في البرومبت — سطور الـskills الشغالة بس.

مفيش dependency جديدة: الـfrontmatter بيتقرا بمحلل صغير هنا (مفاتيح، قيم،
وقوايم بالشكل `[a, b]` أو `- بند`)، وأي حاجة غريبة بترمي `SkillParseError`
بدل ما تتجاهل بصمت.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping, Sequence

SKILL_FILE = "SKILL.md"

READY = "ready"
HIDDEN = "hidden"
BROKEN = "broken"


class SkillParseError(ValueError):
    """الـSKILL.md مش مفهوم — الـskill بيفضل موجود بحالة مكسورة."""


@dataclass
class Skill:
    id: str
    title: str
    description: str = ""
    path: str = ""
    needs_env: tuple[str, ...] = ()
    needs_bridge: tuple[str, ...] = ()
    status: str = READY
    reason: str = ""
    body: str = ""

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "needs_env": list(self.needs_env),
            "needs_bridge": list(self.needs_bridge),
            "status": self.status,
            "reason": self.reason,
        }


def _scalar(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _list_value(value: str) -> tuple[str, ...]:
    text = value.strip()
    if not text:
        return ()
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return ()
        return tuple(_scalar(part) for part in inner.split(",") if _scalar(part))
    return (_scalar(text),)


def parse_skill_md(text: str, *, fallback_id: str = "", path: str = "") -> Skill:
    """يقرا SKILL.md كامل. بيرمي SkillParseError لو الـfrontmatter مكسور."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        raise SkillParseError("مفيش frontmatter في أول الملف")

    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        raise SkillParseError("الـfrontmatter مفتوح ومش مقفول")

    meta: dict[str, object] = {}
    pending_key: str | None = None
    for raw in lines[1:end]:
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if raw.lstrip().startswith("- "):
            if pending_key is None:
                raise SkillParseError("قايمة من غير مفتاح")
            current = meta.get(pending_key)
            items = list(current) if isinstance(current, tuple) else []
            items.append(_scalar(raw.lstrip()[2:]))
            meta[pending_key] = tuple(items)
            continue
        if ":" not in raw:
            raise SkillParseError(f"سطر مش مفهوم: {raw.strip()[:40]}")
        key, _, value = raw.partition(":")
        key = key.strip().lower()
        if not key:
            raise SkillParseError("مفتاح فاضي")
        value = value.strip()
        if value == "":
            meta[key] = ()
            pending_key = key
            continue
        pending_key = None
        if key in ("needs_env", "needs_bridge"):
            meta[key] = _list_value(value)
        else:
            meta[key] = _scalar(value)

    title = str(meta.get("title") or "").strip()
    skill_id = str(meta.get("id") or fallback_id).strip()
    if not skill_id:
        raise SkillParseError("مفيش id ولا اسم فولدر")
    body = "\n".join(lines[end + 1:]).strip()
    return Skill(
        id=skill_id,
        title=title or skill_id,
        description=str(meta.get("description") or "").strip(),
        path=path,
        needs_env=tuple(str(item) for item in (meta.get("needs_env") or ())),
        needs_bridge=tuple(str(item) for item in (meta.get("needs_bridge") or ())),
        body=body,
    )


def load(root: str | os.PathLike | None) -> list[Skill]:
    """كل الـskills تحت الفولدر. الفولدر المش موجود = قايمة فاضية،
    والـSKILL.md المكسور بيرجع بحالة broken ومش بيتشال."""
    if not root:
        return []
    base = Path(root)
    if not base.is_dir():
        return []
    skills: list[Skill] = []
    for entry in sorted(base.iterdir()):
        if not entry.is_dir() or entry.name.startswith((".", "_")):
            continue
        target = entry / SKILL_FILE
        if not target.is_file():
            skills.append(Skill(
                id=entry.name, title=entry.name, path=str(target),
                status=BROKEN, reason=f"مفيش {SKILL_FILE} في الفولدر"))
            continue
        try:
            text = target.read_text(encoding="utf-8")
        except OSError as error:
            skills.append(Skill(
                id=entry.name, title=entry.name, path=str(target),
                status=BROKEN, reason=f"الملف مش مقروء: {type(error).__name__}"))
            continue
        try:
            skills.append(parse_skill_md(text, fallback_id=entry.name, path=str(target)))
        except SkillParseError as error:
            skills.append(Skill(
                id=entry.name, title=entry.name, path=str(target),
                status=BROKEN, reason=str(error)))
    return skills


def _missing(skill: Skill, env: Mapping[str, str], bridges: Iterable[str]) -> list[str]:
    have_bridges = {str(item).strip() for item in bridges}
    gaps = [f"متغير {name} مش متظبّط" for name in skill.needs_env if not str(env.get(name) or "").strip()]
    gaps += [f"الجسر {name} مش موجود" for name in skill.needs_bridge if name not in have_bridges]
    return gaps


def evaluate(skills: Sequence[Skill], *, env: Mapping[str, str],
             bridges: Iterable[str] = ()) -> list[Skill]:
    """بيحدّد الحالة النهائية لكل skill: شغالة، مخفية (متطلبات ناقصة)، أو مكسورة."""
    bridges = list(bridges)
    out: list[Skill] = []
    for skill in skills:
        if skill.status == BROKEN:
            out.append(skill)
            continue
        gaps = _missing(skill, env, bridges)
        if gaps:
            out.append(Skill(**{**skill.__dict__, "status": HIDDEN,
                                "reason": " · ".join(gaps)}))
        else:
            out.append(Skill(**{**skill.__dict__, "status": READY, "reason": ""}))
    return out


def catalogue(root: str | os.PathLike | None, *, env: Mapping[str, str],
              bridges: Iterable[str] = ()) -> dict:
    """تقسيم للواجهة/الاختبار: اللي الوكيل بيشوفه، المخفي وسببه، والمكسور وسببه."""
    graded = evaluate(load(root), env=env, bridges=bridges)
    return {
        "visible": [s.as_dict() for s in graded if s.status == READY],
        "hidden": [s.as_dict() for s in graded if s.status == HIDDEN],
        "broken": [s.as_dict() for s in graded if s.status == BROKEN],
    }


def prompt_block(root: str | os.PathLike | None, *, env: Mapping[str, str],
                 bridges: Iterable[str] = ()) -> str:
    """سطور المهارات الشغالة بس. فاضي لو مفيش ولا مهارة شغالة —
    يعني البرومبت زي ما هو بالحرف."""
    visible = [s for s in evaluate(load(root), env=env, bridges=bridges) if s.status == READY]
    if not visible:
        return ""
    lines = [f"- {skill.title}: {skill.description}".rstrip(": ") for skill in visible]
    return "مهارات متاحة لك دلوقتي (اتبع تعليماتها لو الطلب دخل فيها):\n" + "\n".join(lines)


def default_root() -> Path:
    """فولدر المهارات في المشروع (مش موجود = مفيش مهارات، مش خطأ).

    `KEMET_SKILLS_DIR` بيغيّره — مفيد للاختبار المحلي ولما المهارات تتحفظ
    بره الشجرة.
    """
    override = os.environ.get("KEMET_SKILLS_DIR", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parent.parent / "skills"


_CACHE: dict[str, tuple[tuple, str]] = {}


def prompt_block_cached(*, env: Mapping[str, str] | None = None,
                        bridges: Iterable[str] = (),
                        root: str | os.PathLike | None = None) -> str:
    """نفس `prompt_block` بكاش على وقت تعديل الملفات — البرومبت بيتبني كل رسالة."""
    base = Path(root) if root is not None else default_root()
    bridges = tuple(bridges)
    try:
        stamp = tuple(sorted(
            (str(item), item.stat().st_mtime_ns)
            for item in base.glob("*/" + SKILL_FILE)
        )) if base.is_dir() else ()
    except OSError:
        return prompt_block(base, env=env or os.environ, bridges=bridges)
    key = str(base)
    cached = _CACHE.get(key)
    if cached is not None and cached[0] == stamp:
        return cached[1]
    block = prompt_block(base, env=env or os.environ, bridges=bridges)
    _CACHE[key] = (stamp, block)
    return block
