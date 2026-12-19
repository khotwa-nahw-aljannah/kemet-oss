from kemet_ext import source_data_checks as c


def test_a_paper_keeps_its_id_and_version():
    out = c.paper_version("arXiv:1234", "1", "2")
    assert out["id"] == "arXiv:1234" and out["changed"] is True


def test_the_same_version_is_not_flagged():
    assert c.paper_version("p1", "2", "2")["changed"] is False


def test_a_paper_without_an_id_is_refused():
    assert c.paper_version("", "1")["ok"] is False


def test_an_fx_rate_is_shown_with_its_date():
    out = c.fx_rate("USD", "EGP", 48.5, "2026-12-12")
    assert "بتاريخ 2026-12-12" in out["verdict"] and "مرجعي" in out["verdict"]


def test_a_rate_without_a_date_is_refused():
    assert c.fx_rate("USD", "EGP", 48.5, "")["ok"] is False


def test_a_rate_for_another_date_is_refused():
    out = c.fx_rate("USD", "EGP", 48.5, "2026-12-10", asked_date="2026-12-12")
    assert out["ok"] is False and "مرفوض للتاريخ" in out["verdict"]


def test_a_stock_notice_is_not_a_price():
    out = c.stock_guard({"Information": "rate limit reached"})
    assert out["ok"] is False and "ملاحظة حدود" in out["verdict"]


def test_a_stock_price_carries_its_last_update():
    out = c.stock_guard({"close": 100, "interval": "يومي", "last_updated": "2026-12-12"})
    assert out["ok"] is True and "آخر تحديث" in out["verdict"]


def test_a_stock_response_without_a_price_is_refused():
    assert c.stock_guard({"interval": "daily"})["ok"] is False


def test_price_and_market_cap_are_kept_apart():
    out = c.crypto_fields({"price": 100, "market_cap": 1000, "volume": 5}, "USD")
    assert "السعر" in out["fields"] and "القيمة السوقية" in out["fields"]


def test_cents_are_converted_with_decimal():
    out = c.smallest_unit(100, "cent", 100)
    assert out["value"] == 1.0


def test_decimal_sums_avoid_float_drift():
    out = c.money_sum([0.1, 0.2])
    assert out["rounded"] == 0.3


def test_a_bad_value_in_the_sum_is_reported():
    assert c.money_sum([1, "x"])["ok"] is False


def test_valid_coordinates_pass():
    assert c.geo_point(31.4, 31.8)["ok"] is True


def test_swapped_coordinates_are_caught():
    out = c.geo_point(31.8, 200)
    assert out["ok"] is False


def test_a_latitude_out_of_range_is_refused():
    assert c.geo_point(95, 30)["ok"] is False


def test_an_exact_address_is_labelled_exact():
    out = c.geocode_precision({"location_type": "ROOFTOP", "address": "شارع ١"})
    assert out["exact"] is True and "مطابقة دقيقة" in out["label"]


def test_an_approximate_address_is_not_presented_as_confirmed():
    out = c.geocode_precision({"location_type": "APPROXIMATE", "address": "دمياط"})
    assert out["exact"] is False and "تقريبي" in out["label"]


def test_a_route_without_duration_does_not_invent_an_eta():
    out = c.route_fields({"distance": "10 km"})
    assert out["partial"] is True and "مفيش وقت وصول" in out["verdict"]


def test_a_complete_route_passes():
    assert c.route_fields({"distance": "10 km", "duration": "15 min"})["partial"] is False


def test_a_missing_file_is_reported_as_missing():
    assert c.drive_access({})["exists"] is False


def test_an_unreadable_file_is_reported_as_a_permission_issue():
    out = c.drive_access({"id": "f1", "name": "تقرير", "can_download": False})
    assert out["exists"] is True and out["readable"] is False


def test_a_readable_file_passes():
    assert c.drive_access({"id": "f1", "name": "x"})["ok"] is True


def test_a_pdf_that_is_really_html_is_refused():
    out = c.real_type("report.pdf", "text/html")
    assert out["ok"] is False and "مرفوض" in out["verdict"]


def test_a_matching_type_passes():
    assert c.real_type("report.pdf", "application/pdf")["ok"] is True


def test_an_unknown_type_is_refused():
    assert c.real_type("file.bin", "")["ok"] is False


def test_an_unsupported_export_format_is_named():
    out = c.export_format("document", "pptx")
    assert out["ok"] is False and "مش مدعومة" in out["verdict"]


def test_a_json_error_instead_of_a_file_is_caught():
    assert c.export_format("document", "pdf", content_type="application/json")["ok"] is False


def test_a_supported_export_passes():
    assert c.export_format("document", "pdf", content_type="application/pdf", size=5000)["ok"] is True


def test_a_temp_file_is_cleaned_up():
    out = c.temp_file("/tmp/x.pdf")
    assert out["cleanup"] is True and out["keep"] is False


def test_a_permanent_file_is_kept_when_asked():
    assert c.temp_file("/downloads/x.pdf", permanent=True)["keep"] is True


def test_a_stale_download_link_is_refused():
    assert c.download_fresh("v1", "v2")["ok"] is False


def test_a_fresh_download_passes():
    assert c.download_fresh("v2", "v2")["ok"] is True
