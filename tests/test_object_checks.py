from kemet_ext import object_checks as o


def test_an_expired_download_link_needs_a_new_one():
    out = o.download_link("2026-12-13T10:00:00", "2026-12-13T11:00:00")
    assert out["ok"] is False and "رابط جديد" in out["verdict"]


def test_a_live_download_link_is_temporary():
    out = o.download_link("2026-12-13T12:00:00", "2026-12-13T11:00:00")
    assert out["ok"] is True and "مؤقت" in out["verdict"]


def test_a_multi_file_export_reports_the_failures_by_name():
    out = o.multi_export([{"name": "أ", "ok": True}, {"name": "ب", "ok": False}])
    assert out["ok"] is False and "ب" in out["verdict"]


def test_a_clean_multi_export_passes():
    assert o.multi_export([{"name": "أ", "ok": True}])["ok"] is True


def test_duplicate_ids_are_removed_keeping_the_order():
    out = o.dedupe_ids([{"id": "1", "name": "أ"}, {"id": "1", "name": "أ"},
                        {"id": "2", "name": "ب"}])
    assert [r["id"] for r in out["rows"]] == ["1", "2"] and out["duplicates"] == ["1"]


def test_the_same_id_with_two_names_is_a_conflict():
    out = o.dedupe_ids([{"id": "1", "name": "أ"}, {"id": "1", "name": "ب"}])
    assert out["conflicts"] and "اسمين مختلفين" in out["verdict"]


def test_rfc3339_dates_parse():
    out = o.parse_date("2026-12-13T21:30:00Z", "rfc3339")
    assert out["ok"] is True and out["date_only"] is False


def test_unix_timestamps_parse():
    assert o.parse_date("1765665000", "unix")["ok"] is True


def test_a_date_only_value_is_marked_date_only():
    out = o.parse_date("2026-12-13", "date")
    assert out["date_only"] is True


def test_an_unparseable_date_is_refused_not_guessed():
    assert o.parse_date("١٣/١٢/٢٠٢٦", "rfc3339")["ok"] is False


def test_an_unknown_date_format_is_refused():
    assert o.parse_date("2026-12-13", "arabic")["ok"] is False


def test_an_all_day_event_keeps_its_dates():
    out = o.all_day_event("2026-12-13", "2026-12-15")
    assert out["all_day"] is True and out["days"] == 3 and out["tz_shifted"] is False


def test_an_all_day_event_ending_before_it_starts_is_refused():
    assert o.all_day_event("2026-12-15", "2026-12-13")["ok"] is False


def test_an_event_ending_before_it_starts_is_refused():
    assert o.event_bounds("2026-12-13T12:00:00", "2026-12-13T11:00:00")["ok"] is False


def test_a_zero_length_event_is_refused_unless_supported():
    assert o.event_bounds("2026-12-13T12:00:00", "2026-12-13T12:00:00")["ok"] is False
    assert o.event_bounds("2026-12-13T12:00:00", "2026-12-13T12:00:00",
                          instant_ok=True)["ok"] is True


def test_a_normal_event_reports_its_duration():
    assert o.event_bounds("2026-12-13T12:00:00", "2026-12-13T13:30:00")["minutes"] == 90


def test_an_unsupported_recurrence_rule_is_refused():
    out = o.rrule_check("FREQ=WEEKLY;BYDAY=MO;BYSETPOS=1")
    assert out["ok"] is False and "BYSETPOS" in out["verdict"]


def test_a_supported_rule_gets_a_summary_and_a_preview():
    out = o.rrule_check("FREQ=WEEKLY;BYDAY=MO,WE;UNTIL=2027-01-01")
    assert out["ok"] is True and "MO,WE" in out["summary"] and out["needs_preview"] is True


def test_multiple_calendars_need_an_explicit_choice():
    out = o.calendar_choice([{"id": "1", "name": "شخصي"}, {"id": "2", "name": "عمل"}], "")
    assert out["ok"] is False and "اختيار صريح" in out["verdict"]


def test_one_calendar_is_used_and_shown():
    out = o.calendar_choice([{"id": "1", "name": "شخصي"}], "")
    assert out["ok"] is True and out["preview"] == "شخصي"


def test_a_chosen_calendar_outside_the_list_is_refused():
    assert o.calendar_choice([{"id": "1", "name": "x"}], "9")["ok"] is False


def test_adding_attendees_without_sending_invites_is_flagged():
    out = o.invite_guard(["a@x"], send_invites=False)
    assert out["ok"] is False and out["needs_approval"] is True


def test_sending_invites_after_approval_passes():
    assert o.invite_guard(["a@x"], send_invites=True)["ok"] is True


def test_an_rsvp_change_needs_approval_because_it_notifies_the_organiser():
    out = o.rsvp_change("needsAction", "accepted", notify=True)
    assert out["ok"] is False and out["notifies_organizer"] is True


def test_an_unchanged_rsvp_sends_nothing():
    assert o.rsvp_change("accepted", "accepted")["changed"] is False


def test_a_public_meeting_is_refused_by_default():
    assert o.meeting_link("zoom", public=True)["ok"] is False


def test_a_private_meeting_is_created_with_a_link_after_success():
    out = o.meeting_link("zoom")
    assert out["ok"] is True and out["link_after_success"] is True


def test_an_unknown_meeting_provider_is_refused():
    assert o.meeting_link("myspace")["ok"] is False


def test_a_workspace_mismatch_blocks_the_write():
    out = o.workspace_match({"workspace": "A"}, {"workspace": "B"})
    assert out["ok"] is False and "مرفوض" in out["verdict"]


def test_a_matching_workspace_passes():
    assert o.workspace_match({"workspace": "A"}, {"workspace": "A"})["ok"] is True


def test_a_private_channel_without_membership_is_refused():
    out = o.private_channel({"is_private": True}, {"member": False})
    assert out["ok"] is False and "قناة خاصة" in out["verdict"]


def test_a_public_channel_is_readable():
    assert o.private_channel({"is_private": False}, {})["ok"] is True


def test_a_broadcast_mention_needs_its_own_confirmation():
    out = o.channel_notice({"name": "عام", "members": 400}, "خدوا بالكم @channel")
    assert out["ok"] is False and out["broadcast"] is True


def test_a_normal_message_shows_the_audience_size():
    out = o.channel_notice({"name": "عام", "members": 40}, "رسالة عادية")
    assert out["ok"] is True and "40" in out["verdict"]
