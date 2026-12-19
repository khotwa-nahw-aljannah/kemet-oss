from kemet_ext.conversations import ConversationStore, layout


def store():
    s = ConversationStore(today="2026-12-13")
    return s


def test_a_new_chat_starts_empty_and_is_selected():
    s = store()
    conv = s.new()
    assert conv.messages == [] and s.current == conv.id


def test_the_first_question_names_the_chat():
    s = store()
    s.new()
    s.say("user", "إعراب الفاعل في سورة البقرة", now="2026-12-13T10:42:00")
    assert s.items[s.current].title.startswith("إعراب الفاعل")


def test_a_renamed_chat_keeps_its_messages():
    s = store()
    s.new()
    s.say("user", "سؤال", now="2026-12-13T10:00:00")
    out = s.rename(s.current, "مراجعة النحو")
    assert out["ok"] is True and s.items[s.current].messages


def test_an_empty_name_is_refused():
    s = store()
    s.new()
    assert s.rename(s.current, "   ")["ok"] is False


def test_the_sidebar_groups_by_day():
    s = store()
    a = s.new("النهاردة", now="2026-12-13T09:00:00")
    b = s.new("أمس", now="2026-12-12T09:00:00")
    c = s.new("قبل تلات أيام", now="2026-12-10T09:00:00")
    d = s.new("قديمة", now="2026-11-01T09:00:00")
    groups = {row["group"]: [i["title"] for i in row["items"]] for row in s.sidebar()}
    assert groups["النهاردة"] == ["النهاردة"]
    assert groups["أمس"] == ["أمس"]
    assert groups["آخر ٧ أيام"] == ["قبل تلات أيام"]
    assert groups["أقدم"] == ["قديمة"]


def test_the_sidebar_shows_the_last_message_and_time():
    s = store()
    s.new("محادثة")
    s.say("user", "السؤال", now="2026-12-13T10:42:00")
    rows = [i for row in s.sidebar() for i in row["items"] if not i["shared"]]
    assert rows[0]["last"] == "السؤال" and rows[0]["time"] == "10:42"


def test_the_open_chat_is_marked_active():
    s = store()
    a = s.new("أولى", now="2026-12-13T09:00:00")
    b = s.new("تانية", now="2026-12-13T10:00:00")
    s.open(a.id)
    active = [i["id"] for row in s.sidebar() for i in row["items"] if i["active"]]
    assert active == [a.id]


def test_opening_an_old_chat_continues_it():
    s = store()
    a = s.new("قديمة", now="2026-12-01T09:00:00")
    s.say("user", "أول سؤال", now="2026-12-01T09:05:00")
    s.new("جديدة", now="2026-12-13T09:00:00")
    assert s.open(a.id)["ok"] is True
    s.say("user", "تكملة", now="2026-12-13T11:00:00")
    assert [m.text for m in s.items[a.id].messages] == ["أول سؤال", "تكملة"]


def test_a_deleted_chat_leaves_the_sidebar():
    s = store()
    a = s.new("هتتمسح", now="2026-12-13T09:00:00")
    s.delete(a.id)
    assert all(i["id"] != a.id for row in s.sidebar() for i in row["items"])


def test_search_finds_a_chat_by_its_messages():
    s = store()
    a = s.new("محادثة", now="2026-12-13T09:00:00")
    s.say("user", "الفرق بين الحال والتمييز", now="2026-12-13T09:10:00")
    s.new("تانية", now="2026-12-13T10:00:00")
    hits = s.search("التمييز")
    assert hits and hits[0]["id"] == a.id and hits[0]["matches"] == 1


def test_search_prefers_a_title_match():
    s = store()
    a = s.new("التمييز", now="2026-12-13T09:00:00")
    b = s.new("محادثة", now="2026-12-13T10:00:00")
    s.open(b.id)
    s.say("user", "كلام عن التمييز", now="2026-12-13T10:10:00")
    assert s.search("التمييز")[0]["id"] == a.id


def test_speaking_without_an_open_chat_is_refused():
    assert store().say("user", "سؤال")["ok"] is False


def test_arabic_puts_the_sidebar_on_the_right():
    assert layout("ar")["side"] == "يمين" and layout("ar-EG")["rtl"] is True


def test_english_puts_the_sidebar_on_the_left():
    assert layout("en")["side"] == "شمال"


def test_a_narrow_screen_uses_a_drawer():
    assert layout("ar", width=430)["drawer"] is True
    assert layout("ar", width=1200)["drawer"] is False


def test_the_shared_thread_is_pinned_at_the_top():
    s = store()
    s.new("محلية", now="2026-12-13T11:00:00")
    first = s.sidebar()[0]
    assert first["group"] == "المحادثة المشتركة"
    assert first["items"][0]["shared"] is True


def test_a_telegram_message_lands_in_the_shared_thread_only():
    s = store()
    local = s.new("محلية", now="2026-12-13T09:00:00")
    s.say("user", "من تيليجرام", channel="telegram", now="2026-12-13T10:00:00")
    assert [m.text for m in s.items["conv-shared"].messages] == ["من تيليجرام"]
    assert s.items[local.id].messages == []


def test_a_whatsapp_message_also_lands_in_the_shared_thread():
    s = store()
    s.say("user", "من واتساب", channel="whatsapp", now="2026-12-13T10:00:00")
    assert s.items["conv-shared"].messages[0].text == "من واتساب"


def test_the_shared_thread_carries_all_three_channels():
    s = store()
    row = s.sidebar()[0]["items"][0]
    assert row["channels"] == ["telegram", "whatsapp", "app"]


def test_a_local_chat_is_app_only():
    s = store()
    s.new("محلية", now="2026-12-13T09:00:00")
    rows = [i for row in s.sidebar() for i in row["items"] if not i["shared"]]
    assert rows[0]["channels"] == ["app"]
