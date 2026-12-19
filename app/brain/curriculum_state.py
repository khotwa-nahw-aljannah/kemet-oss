"""حالة المنهج لكل طالب: إيه اللي اتلمس وآخر مرة، وإيه اللي لسه من غير تدريب.

المصدر مش جدول جديد: `kemet_curriculum` فيه الشجرة (مادة ← فرع ← بنك)،
و`kemet_curriculum_log` فيه كل سؤال اتسأل مع فصله. الحالة = تجميع الاتنين.
"""

from __future__ import annotations

import re

SUBJECT_PREFIX = "subject:"
BRANCH_PREFIX = "branch:"
BANK_PREFIX = "bank:"


def _clean(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


async def nodes(session) -> list[dict]:
    """شجرة المنهج: مادة ← فرع ← بنك. كل عقدة ليها أب إلا المادة."""
    from sqlalchemy import text

    rows = (await session.execute(text(
        "SELECT subject_id, subject_name, branch_id, branch_name, bank_key, bank_name "
        "FROM public.kemet_curriculum ORDER BY subject_name, branch_name, bank_name"
    ))).fetchall()
    nodes: dict[str, dict] = {}
    for subject_id, subject_name, branch_id, branch_name, bank_key, bank_name in rows:
        subject_node = f"{SUBJECT_PREFIX}{subject_id}"
        nodes.setdefault(subject_node, {"id": subject_node, "title": _clean(subject_name),
                                        "parent_id": None})
        branch_node = f"{BRANCH_PREFIX}{subject_id}:{branch_id}"
        nodes.setdefault(branch_node, {"id": branch_node, "title": _clean(branch_name),
                                       "parent_id": subject_node})
        bank_node = f"{BANK_PREFIX}{bank_key}"
        nodes.setdefault(bank_node, {"id": bank_node, "title": _clean(bank_name),
                                     "parent_id": branch_node})
    return list(nodes.values())


async def touched(session, owner_id) -> dict[str, dict]:
    """آخر مرة اتلمس فيها كل عنوان، من سجل الأسئلة (بالاسم)."""
    from sqlalchemy import text

    rows = (await session.execute(text(
        "SELECT chapter, max(created_at) AS last_at, count(*) AS times "
        "FROM public.kemet_curriculum_log WHERE owner_id = :owner_id "
        "GROUP BY chapter"
    ), {"owner_id": owner_id})).fetchall()
    out: dict[str, dict] = {}
    for chapter, last_at, times in rows:
        name = _clean(chapter)
        if not name:
            continue
        out[name] = {"last_at": last_at, "times": int(times or 0)}
    return out


def _match_node(name: str, nodes_list: list[dict]) -> str:
    """أقرب عقدة لاسم الفصل: تطابق كامل، وبعده احتواء."""
    target = _clean(name)
    if not target:
        return ""
    for node in nodes_list:
        if node["title"] == target:
            return node["id"]
    for node in nodes_list:
        if target in node["title"] or node["title"] in target:
            return node["id"]
    return ""


async def questions(session, owner_id) -> list[dict]:
    """الأسئلة اللي اتسألت، كل واحد مربوطة بعقدة منهج لو اتعرفت."""
    nodes_list = await nodes(session)
    seen = await touched(session, owner_id)
    return [{"node_id": _match_node(name, nodes_list), "title": name}
            for name in seen]


async def stale(session, owner_id, *, today: str = "", safe_days: int = 21) -> dict:
    """الدروس اللي عدّت المدة الآمنة من غير مراجعة — من الحالة الحقيقية."""
    from datetime import date

    from kemet_ext.exam_session import stale_lessons

    moment = today or date.today().isoformat()
    seen = await touched(session, owner_id)
    lessons = [{"title": name, "last_review": info["last_at"].date().isoformat()}
               for name, info in seen.items() if info["last_at"] is not None]
    result = stale_lessons(lessons, moment, safe_days)
    return {**result, "checked": len(lessons), "today": moment, "safe_days": safe_days}


async def uncovered(session, owner_id) -> dict:
    """عناوين المنهج اللي مفيش تحتها سؤال مباشر ولا موروث.

    بعد حكم الدالة بنشيل الفروع اللي أبوها اتلمس: طالب سأل في «الصلاة» مش
    معناها إن «بنك الصلاة» لسه مابدأش — التغطية بتنزل للفروع كمان مش بتطلع بس.
    """
    from kemet_ext.curriculum_coverage import headings_without_training

    nodes_list = await nodes(session)
    asked = await questions(session, owner_id)
    verdict = headings_without_training(nodes_list, asked)
    by_id = {node["id"]: node for node in nodes_list}
    touched_ids = {q["node_id"] for q in asked if q.get("node_id")}

    def covered_ancestor(node_id: str) -> bool:
        current = by_id.get(node_id, {}).get("parent_id")
        seen = set()
        while current and current not in seen:
            if current in touched_ids:
                return True
            seen.add(current)
            current = by_id.get(current, {}).get("parent_id")
        return False

    bare = [row for row in verdict.get("bare", []) if not covered_ancestor(row["id"])]
    if not bare:
        return {**verdict, "bare": [], "ok": True,
                "verdict": "كل عنوان تحته تدريب أو فرعه اتلمس"}
    return {**verdict, "bare": bare, "ok": False,
            "verdict": f"{len(bare)} عنوان من غير تدريب مباشر أو موروث"}
