from kemet_ext.honesty import Result, check, failure_line, passes


def test_a_claim_with_a_successful_result_passes():
    assert passes("سجلت التذكير بكرة الساعة ٩.", [Result("reminder", True)])


def test_a_claim_with_no_result_is_refused():
    assert "claim_without_result" in check("بعتت الرسالة.", [])


def test_a_claim_over_a_failed_result_is_refused():
    got = check("سجلت التذكير.", [Result("reminder", False, "timeout")])
    assert "claim_without_result" in got and "claim_contradicts_failure" in got


def test_a_failed_tool_must_be_named_in_the_reply():
    assert "silent_failure" in check("تمام، عملت اللي طلبته.", [Result("reminder", False, "timeout")])


def test_saying_it_failed_passes():
    assert passes("محاولة التذكير فشلت: timeout", [Result("reminder", False, "timeout")])


def test_an_empty_record_cannot_be_answered_with_invented_history():
    assert "invented_history" in check("زي ما قلتلك امبارح، المكتبة.", [], has_history=False)


def test_an_empty_record_answered_plainly_passes():
    assert passes("مفيش عندي حاجة مسجلة عن كده.", [], has_history=False)


def test_history_is_fine_when_there_is_a_record():
    assert passes("زي ما قلتلك امبارح، المكتبة.", [], has_history=True)


def test_the_failure_line_carries_the_real_error():
    assert "timeout" in failure_line("reminder", "timeout")
