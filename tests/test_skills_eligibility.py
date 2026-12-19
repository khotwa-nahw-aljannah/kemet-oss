"""أهلية المهارات: اللي متطلباته ناقصة مايشوفهاش الوكيل، والمكسور مايضيعش.

الطلب من صاحب الحساب (١٤ ديسمبر): «فلترة اللي متغيراته/جسوره مش موجودة قبل ما
الوكيل يشوفها، ومعالجة SKILL.md المكسور من غير ما الـskill يضيع».
"""

from pathlib import Path

from app import skills


def make_skill(root: Path, folder: str, text: str) -> Path:
    target = root / folder
    target.mkdir(parents=True, exist_ok=True)
    (target / "SKILL.md").write_text(text, encoding="utf-8")
    return target


GOOD = """---
id: azhari-paper
title: ورقة أزهرية
description: تجهيز ورقة بحثية على نمط الأزهر
needs_env: [KEMET_DATA_DIR]
needs_bridge: [web.search]
---
اكتب الورقة بالشكل المطلوب.
"""


def test_skill_with_its_env_and_bridge_is_visible(tmp_path):
    make_skill(tmp_path, "azhari-paper", GOOD)

    got = skills.catalogue(tmp_path, env={"KEMET_DATA_DIR": "/data"}, bridges=["web.search"])

    assert [item["id"] for item in got["visible"]] == ["azhari-paper"]
    assert got["visible"][0]["title"] == "ورقة أزهرية"
    assert got["hidden"] == [] and got["broken"] == []


def test_skill_with_missing_env_is_hidden_with_the_reason(tmp_path):
    make_skill(tmp_path, "azhari-paper", GOOD)

    got = skills.catalogue(tmp_path, env={}, bridges=["web.search"])

    assert got["visible"] == []
    assert [item["id"] for item in got["hidden"]] == ["azhari-paper"]
    assert "KEMET_DATA_DIR" in got["hidden"][0]["reason"]


def test_skill_with_missing_bridge_is_hidden(tmp_path):
    make_skill(tmp_path, "azhari-paper", GOOD)

    got = skills.catalogue(tmp_path, env={"KEMET_DATA_DIR": "/data"}, bridges=[])

    assert got["visible"] == []
    assert "web.search" in got["hidden"][0]["reason"]


def test_broken_skill_md_keeps_the_skill_with_its_reason(tmp_path):
    make_skill(tmp_path, "azhari-paper", GOOD)
    make_skill(tmp_path, "broken-one", "مفيش frontmatter خالص\n")
    make_skill(tmp_path, "unclosed", "---\nid: unclosed\ntitle: مفتوح\n")

    got = skills.catalogue(tmp_path, env={"KEMET_DATA_DIR": "/data"}, bridges=["web.search"])

    assert [item["id"] for item in got["visible"]] == ["azhari-paper"]
    broken = {item["id"]: item["reason"] for item in got["broken"]}
    assert set(broken) == {"broken-one", "unclosed"}
    assert all(reason for reason in broken.values())


def test_folder_without_skill_md_is_reported_not_dropped(tmp_path):
    (tmp_path / "empty-skill").mkdir()

    got = skills.catalogue(tmp_path, env={}, bridges=[])

    assert [item["id"] for item in got["broken"]] == ["empty-skill"]
    assert "SKILL.md" in got["broken"][0]["reason"]


def test_missing_skills_folder_is_not_an_error(tmp_path):
    got = skills.catalogue(tmp_path / "nope", env={}, bridges=[])

    assert got == {"visible": [], "hidden": [], "broken": []}
    assert skills.prompt_block(tmp_path / "nope", env={}) == ""


def test_prompt_block_lists_only_visible_skills(tmp_path):
    make_skill(tmp_path, "azhari-paper", GOOD)
    make_skill(tmp_path, "needs-key", """---
id: needs-key
title: محتاجة مفتاح
description: مهارة مفتاحها مش موجود
needs_env:
  - KEMET_FAKE_KEY
---
تعليمات.
""")

    block = skills.prompt_block(tmp_path, env={"KEMET_DATA_DIR": "/data"},
                                 bridges=["web.search"])

    assert "ورقة أزهرية" in block
    assert "محتاجة مفتاح" not in block
    assert "KEMET_FAKE_KEY" not in block


def test_block_lists_in_frontmatter_are_read(tmp_path):
    make_skill(tmp_path, "needs-key", """---
id: needs-key
title: محتاجة مفتاح
needs_env:
  - KEMET_FAKE_KEY
  - KEMET_OTHER
---
تعليمات.
""")

    parsed = skills.load(tmp_path)[0]

    assert parsed.needs_env == ("KEMET_FAKE_KEY", "KEMET_OTHER")


def test_broken_frontmatter_line_raises_a_clear_error():
    try:
        skills.parse_skill_md("---\nid: x\nسطر من غير نقطتين\n---\n")
    except skills.SkillParseError as error:
        assert "سطر مش مفهوم" in str(error)
    else:  # pragma: no cover - لو مرفعتش، الاختبار يفشل
        raise AssertionError("المفروض يرمي SkillParseError")


def test_skills_dir_can_be_overridden(tmp_path, monkeypatch):
    make_skill(tmp_path, "azhari-paper", GOOD)
    monkeypatch.setenv("KEMET_SKILLS_DIR", str(tmp_path))

    assert skills.default_root() == tmp_path
    assert [item.id for item in skills.load(skills.default_root())] == ["azhari-paper"]


REPO_SKILLS = Path(__file__).resolve().parent.parent / "skills"


def test_repo_skills_are_all_ready_and_in_the_prompt():
    got = skills.catalogue(REPO_SKILLS, env={}, bridges=["web.search"])

    assert got["broken"] == []
    assert got["hidden"] == []
    ids = {item["id"] for item in got["visible"]}
    assert {"azhari-paper", "study-plan", "azhari-subjects", "exam-night"} <= ids

    block = skills.prompt_block(REPO_SKILLS, env={}, bridges=["web.search"])
    for item in got["visible"]:
        assert item["title"] in block


def test_prompt_block_reaches_the_system_message():
    from app.brain import prompts

    block = skills.prompt_block(REPO_SKILLS, env={}, bridges=["web.search"])
    messages = prompts.build_messages(inbound_text="اشرح لي الإعراب",
                                      skills_block=block)

    assert "ورقة الامتحان الأزهرية" in messages[0].content
    assert messages[0].role == "system"


def test_no_skills_block_leaves_the_prompt_unchanged():
    from app.brain import prompts

    plain = prompts.build_messages(inbound_text="أهلاً")
    with_block = prompts.build_messages(inbound_text="أهلاً", skills_block="")

    assert plain[0].content == with_block[0].content


def test_cached_block_refreshes_when_a_skill_changes(tmp_path):
    make_skill(tmp_path, "azhari-paper", GOOD)
    env = {"KEMET_DATA_DIR": "/data"}
    first = skills.prompt_block_cached(root=tmp_path, env=env, bridges=["web.search"])
    assert "ورقة أزهرية" in first

    make_skill(tmp_path, "later-skill", GOOD.replace("azhari-paper", "later-skill")
               .replace("ورقة أزهرية", "مهارة جديدة"))
    second = skills.prompt_block_cached(root=tmp_path, env=env, bridges=["web.search"])

    assert "مهارة جديدة" in second


def test_the_stream_endpoint_sends_the_skills_to_the_model(db_session_factory, monkeypatch):
    import uuid as uuid_module
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    seen: list[list[dict]] = []

    class _Recording:
        async def stream(self, messages):
            seen.append(messages)
            for word in "تمام، هشتغل بالشكل ده.".split(" "):
                yield word + " "

    from app import model_registry, tool_intent

    async def _no_tool(text):
        return None

    monkeypatch.setattr(tool_intent, "handle", _no_tool)
    monkeypatch.setattr(model_registry, "usable", lambda: [SimpleNamespace(key="fake")])
    monkeypatch.setattr(model_registry, "build", lambda entry: _Recording())
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    app = FastAPI()
    app.include_router(api_router)
    owner = uuid_module.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))

    response = TestClient(app, raise_server_exceptions=False).post(
        "/api/chat/stream", json={"message": "اشرح لي الإعراب"})

    assert response.status_code == 200
    assert seen, "الموديل مااتناداش"
    systems = [item for item in seen[0] if item.get("role") == "system"]
    assert any("ورقة الامتحان الأزهرية" in item["text"] for item in systems)
    assert any("ليلة الامتحان" in item["text"] for item in systems)
    assert seen[0][-1] == {"role": "user", "text": "اشرح لي الإعراب"}
