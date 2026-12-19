"""بند ٧ (مفاتيح في البيئة بس) وبند ٨ (أدوات بدون عملية خارجية)."""

from app.brain import process_guard, secret_scan


def test_no_provider_key_is_written_in_the_repo():
    report = secret_scan.report()
    assert report["ok"] is True, report["findings"]


def test_a_planted_key_is_caught(tmp_path):
    (tmp_path / "config_leak.py").write_text(
        'GEMINI = "AIzaSyD-1234567890abcdefghijklmnopqrstu"\n', encoding="utf-8")
    report = secret_scan.report(tmp_path)
    assert report["ok"] is False
    assert report["findings"][0]["kind"] == "provider_key"


def test_comments_are_not_findings(tmp_path):
    (tmp_path / "notes.py").write_text(
        '# sk-thisIsOnlyAnExampleInAComment123456\n', encoding="utf-8")
    assert secret_scan.report(tmp_path)["ok"] is True


def test_no_tool_shells_out():
    findings = process_guard.scan()
    assert findings == [], findings


def test_a_new_external_call_fails_the_check(tmp_path):
    (tmp_path / "rogue_tool.py").write_text(
        "import subprocess\nsubprocess.run(['ls'])\n", encoding="utf-8")
    findings = process_guard.scan(tmp_path)
    assert findings and findings[0]["call"] == "subprocess"


def test_media_modules_keep_their_exception(tmp_path):
    (tmp_path / "tts.py").write_text("import subprocess\n", encoding="utf-8")
    assert process_guard.scan(tmp_path) == []
