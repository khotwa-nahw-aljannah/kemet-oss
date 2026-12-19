"""أزرار تصدير واستيراد المحادثة موجودة فعلًا في النافذة، ومربوطة بالدوال."""
import os

import pytest

pytest.importorskip("PySide6")

os.environ.setdefault("KEMET_DESKTOP_STUB", "1")
os.environ.setdefault("KEMET_VAULT_SKIP", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kemet_desktop"))


def _desktop_module():
    """ملف سطح المكتب اسمه `app.py` زي حزمة السيرفر `app` بالظبط.

    `import app` بيرجّع حزمة السيرفر لو اتحمّلت الأول، فبنحمّل الملف بمساره
    تحت اسم مميز بدل ما نعتمد على ترتيب الـimports.
    """
    import importlib.util
    import sys

    path = Path(__file__).resolve().parent.parent / "kemet_desktop" / "app.py"
    name = "kemet_desktop_app_under_test"
    module = sys.modules.get(name)
    if module is not None:
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _window():
    from PySide6.QtWidgets import QApplication

    desktop_app = _desktop_module()

    _qapp = QApplication.instance() or QApplication([])
    return desktop_app.build_window()()


def test_conversation_buttons_exist_and_are_wired():
    from PySide6.QtWidgets import QPushButton

    window = _window()
    texts = {b.text() for b in window.findChildren(QPushButton)}
    assert "تصدير المحادثة" in texts
    assert "استيراد المحادثة" in texts
    assert callable(window.export_chat) and callable(window.import_chat)


def test_export_chat_reports_when_nothing_to_export(tmp_path, monkeypatch):
    window = _window()
    window.chat.clear()
    window.export_chat()
    assert "مفيش رسائل" in window.chat.item(window.chat.count() - 1).text()


def test_export_then_import_roundtrip(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    window = _window()
    window.chat.clear()
    window.chat.addItem("أنت: اعمل لي بوستر")
    window.chat.addItem("كيميت: جاهز")

    target = tmp_path / "chat.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(target), "")))
    window.export_chat()
    assert target.exists()

    window.chat.clear()
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (str(target), "")))
    window.import_chat()
    assert window.chat.count() >= 2
    assert "اتضاف" in window.chat.item(window.chat.count() - 1).text()
