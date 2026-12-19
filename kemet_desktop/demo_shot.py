"""صورة للنافذة من غير ما تحتاج شاشة حقيقية (Xvfb أو ويندوز)."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("KEMET_DESKTOP_STUB", "1")
os.environ.setdefault("KEMET_VAULT_SKIP", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import app as desktop_app  # noqa: E402


def main() -> int:
    out = sys.argv[1] if len(sys.argv) > 1 else "kemet_desktop.png"
    qapp = QApplication([])
    qapp.setLayoutDirection(Qt.RightToLeft)
    window = desktop_app.build_window()()
    window.resize(1100, 700)
    window.show()
    window.chat.addItem("أنت: راجع معايا إعراب «العلمُ نورٌ»")
    window.chat.addItem("كيميت: العلمُ: مبتدأ مرفوع وعلامة رفعه الضمة.")
    window.chat.addItem("كيميت: نورٌ: خبر مرفوع وعلامة رفعه الضمة.")
    window.steps_list.addItem("[تم] ١. تحريك المؤشر")
    window.steps_list.addItem("[تم] ٢. الضغط على البرنامج")
    for _ in range(6):
        qapp.processEvents()
    window.refresh_screen()
    for _ in range(3):
        qapp.processEvents()
    window.grab().save(out)
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
