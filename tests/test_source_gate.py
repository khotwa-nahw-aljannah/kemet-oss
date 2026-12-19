"""بوابة سجل المصادر: صفر ادعاء منهجي بلا مصدر على ٢٠ سؤال حقيقي."""
from scripts import check_source_gate


def test_no_curriculum_claim_passes_without_a_source():
    report = check_source_gate.run()

    assert report["claims_without_source"] == 20
    assert report["passed_silently"] == 0
