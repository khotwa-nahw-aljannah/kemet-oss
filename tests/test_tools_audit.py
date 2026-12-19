from kemet_ext import tools_audit


def test_every_catalogued_tool_passes_the_audit():
    out = tools_audit.audit_all()
    assert out["failed"] == [], out["failed"][:3]
    assert out["ok"] == out["tools"]
    assert out["refused_without_grant"] == out["tools"]


def test_the_audit_covers_the_whole_catalog():
    out = tools_audit.audit_all()
    assert out["tools"] == 533 and out["services"] == 95
    assert out["read"] + out["write"] == out["tools"]


def test_every_write_tool_refuses_a_read_only_grant():
    out = tools_audit.audit_all()
    assert out["write"] > 0
    assert out["refused_as_write"] == out["tools"]


def test_every_refusal_carries_an_understandable_reason():
    out = tools_audit.audit_all()
    assert out["clear_message"] == out["tools"]


def test_the_verdict_states_the_numbers():
    out = tools_audit.audit_all()
    assert "533" in out["verdict"] and "95" in out["verdict"]
