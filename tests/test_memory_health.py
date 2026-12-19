import inspect
from app import main

def test_the_memory_health_reports_counts_and_no_memory_text():
    # تأكد أن النقطة تُرجع الأعداد ولا تُخرج أي نص من الحقائق أو الملخصات.
    source = inspect.getsource(main.health_memory)
    assert "own_summaries" in source
    assert "summaries_total" in source
    assert "newest_summary_at" in source
    assert "SELECT summary" not in source
    assert "f.fact" not in source
    assert "s.summary" not in source

def test_the_memory_health_is_read_only():
    # تأكد أن المصدر لا يحتوي على أي استعلام تعديل أو إدراج أو حذف.
    source = inspect.getsource(main.health_memory)
    assert "UPDATE " not in source
    assert "INSERT " not in source
    assert "DELETE " not in source
