from kemet_ext import workspace_checks as w


def test_a_comment_on_a_public_repo_is_flagged_as_public():
    out = w.github_comment({"name": "repo", "public": True}, "نص")
    assert out["public"] is True and "الكل هيشوفه" in out["verdict"]


def test_an_empty_comment_is_refused():
    assert w.github_comment({"name": "repo"}, " ")["ok"] is False


def test_closing_an_issue_needs_confirmation():
    out = w.github_state_change("issue", "open", "closed")
    assert out["ok"] is False and out["needs_confirm"] is True


def test_merging_a_pull_request_needs_confirmation():
    assert w.github_state_change("pull", "open", "merged")["ok"] is False


def test_a_confirmed_state_change_goes_through():
    assert w.github_state_change("issue", "open", "closed", confirmed=True)["ok"] is True


def test_an_invalid_state_for_the_item_type_is_refused():
    assert w.github_state_change("issue", "open", "merged")["ok"] is False


def test_publishing_a_release_needs_extra_approval():
    out = w.github_release("published")
    assert out["needs_extra_approval"] is True


def test_a_draft_needs_no_extra_approval():
    assert w.github_release("draft")["needs_extra_approval"] is False


def test_upload_is_separate_from_publish():
    out = w.upload_vs_publish("feature", "src/x.py")
    assert out["implied_publish"] is False and "عملية منفصلة" in out["verdict"]


def test_an_implied_publish_is_split_out():
    assert w.upload_vs_publish("main", "x.py", then="merge")["implied_publish"] is True


def test_only_the_requested_notion_blocks_change():
    before = [{"id": "a", "text": "1"}, {"id": "b", "text": "2"}]
    after = [{"id": "a", "text": "1"}, {"id": "b", "text": "3"}]
    out = w.notion_update(before, ["b"], after)
    assert out["ok"] is True and out["changed"] == ["b"]


def test_an_unrequested_block_change_is_caught():
    before = [{"id": "a", "text": "1"}, {"id": "b", "text": "2"}]
    after = [{"id": "a", "text": "9"}, {"id": "b", "text": "3"}]
    out = w.notion_update(before, ["b"], after)
    assert out["ok"] is False and out["extra"] == ["a"]


def test_a_row_matching_the_schema_passes():
    out = w.notion_row({"الاسم": "text", "التاريخ": "date"},
                       {"الاسم": "مراجعة", "التاريخ": "2026-12-13"})
    assert out["ok"] is True


def test_a_wrong_property_type_is_named():
    out = w.notion_row({"العدد": "number"}, {"العدد": "كتير"})
    assert out["ok"] is False and "العدد" in out["verdict"]


def test_an_unknown_property_is_named():
    out = w.notion_row({"الاسم": "text"}, {"حقل جديد": "x"})
    assert out["ok"] is False and "مش من خصائص" in out["verdict"]


def test_a_relation_to_a_missing_record_is_refused():
    assert w.notion_relation({}, ["page"])["ok"] is False


def test_a_relation_with_the_wrong_type_is_refused():
    assert w.notion_relation({"id": "x", "type": "database"}, ["page"])["ok"] is False


def test_a_valid_relation_passes():
    assert w.notion_relation({"id": "x", "type": "page"}, ["page"])["ok"] is True


def test_moving_onto_an_existing_name_is_blocked():
    out = w.dropbox_move("/a/x.pdf", "/b/x.pdf", existing="x.pdf")
    assert out["ok"] is False and "منع الاستبدال" in out["policy"]


def test_moving_to_a_free_path_passes():
    assert w.dropbox_move("/a/x.pdf", "/b/x.pdf", existing=None)["ok"] is True


def test_a_public_share_link_needs_explicit_approval():
    out = w.dropbox_share("/x.pdf", "public")
    assert out["ok"] is False and out["needs_explicit_approval"] is True


def test_a_team_share_passes():
    assert w.dropbox_share("/x.pdf", "team")["ok"] is True


def test_only_the_needed_contact_fields_are_used():
    out = w.contacts_fields(["name"], {"name": "أحمد", "phone": "010", "address": "دمياط"})
    assert out["fields"] == {"name": "أحمد"} and "phone" in out["withheld"]


def test_no_known_fields_is_refused():
    assert w.contacts_fields(["address"], {})["ok"] is False


def test_bulk_contact_export_is_off_by_default():
    out = w.contacts_export([{"id": "1"}, {"id": "2"}])
    assert out["ok"] is False and "مقفول افتراضيًا" in out["verdict"]


def test_a_single_contact_export_passes():
    out = w.contacts_export([{"id": "1", "name": "أ"}], single_id="1")
    assert out["ok"] is True and out["record"]["name"] == "أ"


def test_a_table_outside_the_allowed_scope_is_refused():
    out = w.db_scope("proj", "users", [("proj", "orders")])
    assert out["ok"] is False and "مش من الجداول" in out["verdict"]


def test_an_allowed_table_passes():
    assert w.db_scope("proj", "orders", [("proj", "orders")])["ok"] is True


def test_an_empty_result_is_not_a_permission_denial():
    out = w.rls_result([])
    assert out["state"] == "فاضي" and "سياسات الصفوف" in out["verdict"]


def test_a_denied_result_says_it_is_a_permission_problem():
    out = w.rls_result([], denied=True)
    assert out["state"] == "مرفوض" and "مش عنده وصول" in out["verdict"]


def test_rows_are_returned_with_a_count():
    assert w.rls_result([{"a": 1}])["count"] == 1


def test_fetching_a_whole_table_is_refused():
    assert w.query_cost(["name"], 10, full_table=True)["ok"] is False


def test_an_unspecified_field_list_is_refused():
    assert w.query_cost([], 10)["ok"] is False


def test_a_page_size_out_of_range_is_refused():
    assert w.query_cost(["name"], 500)["ok"] is False


def test_a_bounded_query_passes():
    assert w.query_cost(["name"], 25)["ok"] is True
