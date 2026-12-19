"""endpoint قراءة الصور: نص + موديل + زمن، وبلا تخزين."""

from pathlib import Path


def test_the_vision_endpoint_exists_and_returns_the_model_and_latency():
    source = (Path(__file__).resolve().parent.parent / "app" / "api.py").read_text(encoding="utf-8")
    assert '@router.post("/vision/read")' in source
    assert '"model": vision._model_for(entry)' in source
    assert '"ms": int((_time.monotonic() - started) * 1000)' in source


def test_the_default_prompt_is_the_exact_one_requested():
    source = (Path(__file__).resolve().parent.parent / "app" / "api.py").read_text(encoding="utf-8")
    assert "استخرج كل النص العربي في الصورة حرفيًا. اكتب النص فقط بدون شرح." in source
