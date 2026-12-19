from kemet_ext import offline_data as D


def test_a_costly_network_alerts_when_the_plan_is_limited():
    out = D.costly_network_alert("بيانات محدودة", True)
    assert out["alert"] is True and out["stop_auto_download"] is True


def test_wifi_never_alerts():
    out = D.costly_network_alert("واي فاي", True)
    assert out["alert"] is False


def test_an_unknown_network_kind_is_refused():
    assert D.costly_network_alert("شبكة الجامعة", False)["ok"] is False
