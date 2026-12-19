"""كيميت على ويندوز: شات + شاشة مباشرة + تحكم محلي بإيقاف فوري.

التشغيل:
    python app.py

المفاتيح:
    Esc  = إيقاف فوري (في أي لحظة)
    F5   = صورة للشاشة الآن

مفيش أي دفع ولا شراء ولا إرسال من غير موافقة على الخطوة نفسها.
"""
from __future__ import annotations

import json
import os
import queue
import sys
import threading

from kemet_ext import desktop, localstore, profiles, scheduler
from themes import apply_theme, theme_names, load_theme, save_theme

APP_TITLE = "كيميت"
SERVER_URL = os.environ.get("KEMET_SERVER", "").rstrip("/")


def vault_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Kemet", "vault.db")


def screen_size() -> tuple[int, int]:
    try:
        import mss

        with mss.mss() as sct:
            monitor = sct.monitors[1]
            return monitor["width"], monitor["height"]
    except Exception:
        return (1920, 1080)


class StubDriver:
    """شاشة تجريبية للعرض والتجربة من غير تحكم حقيقي في أي جهاز."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def _image(self, label: str) -> bytes:
        from io import BytesIO

        from PIL import Image, ImageDraw

        img = Image.new("RGB", (1280, 720), "#0A0D14")
        draw = ImageDraw.Draw(img)
        # تدرج هادي يشبه شاشة لابتوب
        for y in range(720):
            shade = int(10 + 16 * (1 - abs(y - 360) / 360))
            draw.line([(0, y), (1280, y)], fill=(shade, shade + 2, shade + 8))
        # عنخ في النص كعلامة كيميت
        cx, cy = 640, 330
        draw.ellipse([cx - 46, cy - 96, cx + 46, cy - 4], outline="#8FD9C8", width=7)
        draw.line([(cx, cy - 4), (cx, cy + 96)], fill="#8FD9C8", width=9)
        draw.line([(cx - 58, cy + 30), (cx + 58, cy + 30)], fill="#8FD9C8", width=7)
        try:
            from PIL import ImageFont

            font = ImageFont.truetype(
                "/usr/share/fonts/truetype/noto/NotoSansArabicUI-Regular.ttf", 34)
        except OSError:
            font = None
        if font is not None:
            draw.text((640, 566), "شاشة تجريبية - كيميت", font=font, fill="#7FB9AE", anchor="mm")
        draw.text((24, 690), str(label)[:40], fill="#2C3A46")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def move(self, x, y):
        self.calls.append(("move", x, y))

    def click(self, x, y):
        self.calls.append(("click", x, y))

    def type(self, text):
        self.calls.append(("type", text))

    def key(self, name):
        self.calls.append(("key", name))

    def scroll(self, dy):
        self.calls.append(("scroll", dy))

    def screenshot(self):
        return self._image(f"steps: {len(self.calls)}")


def build_window():
    """بتبني النافذة. كل استيرادات Qt جوه الدالة عشان الملف يتقرا من غير Qt."""
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QPixmap, QShortcut, QKeySequence
    from PySide6.QtWidgets import (
        QApplication, QComboBox, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
        QMainWindow, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget,
    )

    class Window(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle(APP_TITLE)
            self.resize(1100, 700)
            self.agent = desktop.DesktopAgent(
                driver=None, policy=desktop.Policy(screen_size=screen_size()),
                out_dir=os.path.join(os.path.expanduser("~"), "KemetShots"),
            )
            self.driver = None
            self._pending: list[desktop.Step] = []
            self._approvals: set[str] = set()
            self._queue: queue.Queue = queue.Queue()
            self.vault = None
            self.sched = scheduler.Scheduler()
            self._quitting = False
            self.profiles = profiles.Profiles(os.path.join(
                os.environ.get("APPDATA") or os.path.expanduser("~"), "Kemet", "profiles"))
            self._build()
            self._open_vault()
            self._wire_shortcuts()
            self._start_driver()
            self._start_ticker()

        # ---------------------------------------------------------------- UI
        def _build(self) -> None:
            split = QSplitter(Qt.Horizontal)

            left = QWidget()
            left_layout = QVBoxLayout(left)
            left_layout.setContentsMargins(10, 10, 10, 10)
            left_layout.setSpacing(8)

            chat_box = QGroupBox("المحادثة")
            chat_layout = QVBoxLayout(chat_box)
            chat_layout.setContentsMargins(8, 8, 8, 8)
            self.chat = QListWidget()
            self.input = QLineEdit()
            self.input.setPlaceholderText("اكتب طلبك لكيميت…")
            send = QPushButton("ابعت")
            send.clicked.connect(self.on_send)
            self.input.returnPressed.connect(self.on_send)
            row = QHBoxLayout()
            row.addWidget(self.input)
            row.addWidget(send)
            chat_layout.addWidget(self.chat, 1)
            chat_layout.addLayout(row)
            conv_row = QHBoxLayout()
            export_btn = QPushButton("تصدير المحادثة")
            export_btn.clicked.connect(self.export_chat)
            import_btn = QPushButton("استيراد المحادثة")
            import_btn.clicked.connect(self.import_chat)
            conv_row.addWidget(export_btn)
            conv_row.addWidget(import_btn)
            chat_layout.addLayout(conv_row)

            steps_box = QGroupBox("الخطوات (كل خطوة بصورة)")
            steps_layout = QVBoxLayout(steps_box)
            steps_layout.setContentsMargins(8, 8, 8, 8)
            self.steps_list = QListWidget()
            steps_layout.addWidget(self.steps_list)

            left_layout.addWidget(chat_box, 3)
            left_layout.addWidget(steps_box, 2)

            right = QWidget()
            right_layout = QVBoxLayout(right)
            right_layout.setContentsMargins(10, 10, 10, 10)
            right_layout.setSpacing(8)
            screen_box = QGroupBox("شاشة الجهاز")
            screen_layout = QVBoxLayout(screen_box)
            screen_layout.setContentsMargins(8, 8, 8, 8)
            self.screen = QLabel("الشاشة")
            self.screen.setAlignment(Qt.AlignCenter)
            self.screen.setMinimumSize(480, 320)
            self.screen.setStyleSheet("background:#111; color:#bbb;")
            screen_layout.addWidget(self.screen, 1)
            stop = QPushButton("إيقاف فوري (Esc)")
            stop.setObjectName("stop")
            stop.clicked.connect(self.on_stop)
            right_layout.addWidget(screen_box, 1)
            right_layout.addWidget(stop)

            split.addWidget(left)
            split.addWidget(right)
            split.setSizes([420, 680])
            self.setCentralWidget(split)

            self.tray = None
            self._setup_tray()

            self.sched_timer = QTimer(self)
            self.sched_timer.timeout.connect(self._tick_scheduler)
            self.sched_timer.start(30000)
            self.statusBar().showMessage(
                f"مضبوط على سيرفر كيميت: {SERVER_URL}" if SERVER_URL else "شغال محليًا — مفيش سيرفر مضبوط"
            )
            self.theme_box = QComboBox()
            self.theme_box.addItems(theme_names())
            self.theme_box.setCurrentText(load_theme())
            self.theme_box.currentTextChanged.connect(self.change_theme)
            self.statusBar().addPermanentWidget(self.theme_box)
            apply_theme(self, self.theme_box.currentText())

        def _setup_tray(self) -> None:
            """التطبيق بيفضل شغال في شريط الإشعارات لما تقفل النافذة."""
            try:
                from PySide6.QtGui import QIcon
                from PySide6.QtWidgets import QMenu, QSystemTrayIcon

                if not QSystemTrayIcon.isSystemTrayAvailable():
                    self.chat.addItem("شريط الإشعارات مش متاح على النظام ده — النافذة هتفضل مفتوحة.")
                    return
                icon = QIcon()
                self.tray = QSystemTrayIcon(icon, self)
                menu = QMenu()
                menu.addAction("افتح كيميت", self.showNormal)
                menu.addAction("إيقاف فوري", self.on_stop)
                menu.addAction("خروج", self.quit_app)
                self.tray.setContextMenu(menu)
                self.tray.setToolTip("كيميت شغال في الخلفية")
                self.tray.show()
            except Exception as exc:
                self.chat.addItem("شريط الإشعارات مش اشتغل — النافذة هتفضل مفتوحة.")

        def _tick_scheduler(self) -> None:
            """كل نص دقيقة: نفّذ المستحق، وقول اللي اتأخر."""
            ran = self.sched.tick(device_online=True)
            for job in ran:
                if job.status == "done":
                    self.chat.addItem(self.sched.to_telegram(job))
            for notice in self.sched.notices():
                self.chat.addItem(notice)

        def switch_profile(self) -> None:
            from PySide6.QtWidgets import QInputDialog

            names = self.profiles.names()
            if not names:
                self.chat.addItem("مفيش ملفات تعريف على الجهاز — اعمل واحد من الأول.")
                return
            name, ok = QInputDialog.getItem(self, "تبديل الحساب", "اختار:", names, 0, False)
            if not ok or not name:
                return
            phrase = self._ask_phrase()
            try:
                self.vault = self.profiles.open(name, phrase)
            except Exception as exc:
                self.chat.addItem("مش هيفتح — الملف مش متوافق أو فيه مشكلة."); print(exc, file=sys.stderr)
                return
            self.chat.addItem(f"اتحوّلت لحساب: {name} ({len(self.vault.names())} حقل).")

        def quit_app(self) -> None:
            self._quitting = True
            self.close()
            from PySide6.QtWidgets import QApplication

            QApplication.quit()

        def closeEvent(self, event) -> None:  # noqa: N802 - اسمه كده في Qt
            """قفل النافذة مبيقفلش التطبيق: بيفضل في الخلفية."""
            if self._quitting or self.tray is None:
                event.accept()
                return
            event.ignore()
            self.hide()
            self.tray.showMessage("كيميت", "شغال في الخلفية. Esc بيوقف أي مهمة.")

        def _wire_shortcuts(self) -> None:
            from PySide6.QtGui import QShortcut, QKeySequence

            QShortcut(QKeySequence("Escape"), self, self.on_stop)
            QShortcut(QKeySequence("F5"), self, self.snap_now)

        # -------------------------------------------------------------- خزنة
        def _open_vault(self) -> None:
            from PySide6.QtWidgets import QInputDialog, QLineEdit

            if os.environ.get("KEMET_VAULT_SKIP") == "1":
                self.chat.addItem("وضع العرض: الخزنة متخطّاة.")
                return
            path = vault_path()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.exists(path):
                for _ in range(3):
                    phrase, ok = QInputDialog.getText(
                        self, "عبارة الاسترداد",
                        "اكتب عبارة الاسترداد بتاعتك:", QLineEdit.Password)
                    if not ok:
                        self.chat.addItem("من غير عبارة الاسترداد مفيش وصول للبيانات.")
                        return
                    try:
                        self.vault = localstore.Vault.open(path, phrase)
                        self.chat.addItem(f"الخزنة اتفتحت ({len(self.vault.names())} حقل).")
                        return
                    except Exception as exc:
                        self.chat.addItem("مش هتفتح — الخزنة أو عبارة الاسترداد مش مظبوطة."); print(exc, file=sys.stderr)
                return
            phrase, ok = QInputDialog.getText(
                self, "خزنة جديدة",
                "اختار عبارة استرداد (هي مفتاح بياناتك — لو ضاعت مفيش رجعة):",
                QLineEdit.Password)
            if ok and phrase.strip():
                try:
                    self.vault = localstore.Vault.create(path, phrase)
                    self.chat.addItem("الخزنة اتعملت على جهازك.")
                except Exception as exc:
                    self.chat.addItem("اتعذر — جرّب تاني، ومفيش حاجة اتغيرت."); print(exc, file=sys.stderr)

        def export_vault(self) -> None:
            from PySide6.QtWidgets import QFileDialog

            if self.vault is None:
                self.chat.addItem("مفيش خزنة مفتوحة.")
                return
            target, _ = QFileDialog.getSaveFileName(self, "تصدير الخزنة",
                                                    "kemet-vault.kemetvault")
            if not target:
                return
            with open(target, "wb") as fh:
                fh.write(self.vault.payload())
            self.chat.addItem(f"اتصدّرت: {target}")

        def import_vault(self) -> None:
            from PySide6.QtWidgets import QFileDialog

            if self.vault is None:
                self.chat.addItem("مفيش خزنة مفتوحة.")
                return
            source, _ = QFileDialog.getOpenFileName(self, "استيراد خزنة")
            if not source:
                return
            try:
                incoming = localstore.Vault.open(source, self._ask_phrase())
            except Exception as exc:
                self.chat.addItem("الاستيراد فشل — الملف مش صالح أو عبارة الاسترداد غلط."); print(exc, file=sys.stderr)
                return
            added = self.vault.merge(incoming)
            self.vault.save()
            self.chat.addItem(f"اتدمج {added} حقل من الملف.")

        def change_theme(self, name: str) -> None:
            apply_theme(self, name)
            save_theme(name)
            if self.theme_box.currentText() != name:
                self.theme_box.blockSignals(True)
                self.theme_box.setCurrentText(name)
                self.theme_box.blockSignals(False)
            self.statusBar().showMessage(f"الثيم: {name}", 4000)

        def _chat_messages(self) -> list:
            return [{"from": "محادثة", "text": self.chat.item(i).text(), "at": ""}
                    for i in range(self.chat.count())]

        def export_chat(self) -> None:
            from PySide6.QtWidgets import QFileDialog

            from kemet_ext import conversation_io

            out = conversation_io.export_conversation(self._chat_messages())
            if not out["ok"]:
                self.chat.addItem(out["verdict"])
                return
            target, _ = QFileDialog.getSaveFileName(self, "تصدير المحادثة", "kemet-chat.json")
            if not target:
                return
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(out["text"])
            self.chat.addItem(f"اتصدّرت المحادثة: {target}")

        def import_chat(self) -> None:
            from PySide6.QtWidgets import QFileDialog

            from kemet_ext import conversation_io

            source, _ = QFileDialog.getOpenFileName(self, "استيراد محادثة")
            if not source:
                return
            with open(source, encoding="utf-8") as fh:
                incoming = conversation_io.import_conversation(fh.read())
            if not incoming["ok"]:
                self.chat.addItem(incoming["verdict"])
                return
            existing = self._chat_messages()
            merged = conversation_io.merge_conversations(existing, incoming["messages"])
            if not merged["ok"]:
                self.chat.addItem(merged["verdict"])
                return
            for r in merged["messages"][len(existing):]:
                self.chat.addItem(r["text"])
            self.chat.addItem(merged["verdict"])

        def _ask_phrase(self) -> str:
            from PySide6.QtWidgets import QInputDialog, QLineEdit

            phrase, _ok = QInputDialog.getText(self, "عبارة الاسترداد",
                                               "عبارة استرداد الملف:",
                                               QLineEdit.Password)
            return phrase

        # ------------------------------------------------------------- driver
        def _start_driver(self) -> None:
            if os.environ.get("KEMET_DESKTOP_STUB") == "1":
                self.driver = StubDriver()
                self.agent.driver = self.driver
                self.chat.addItem("وضع العرض: شاشة تجريبية، مفيش تحكم حقيقي.")
                return
            try:
                self.driver = desktop.PyAutoGUIDriver()
                self.agent.driver = self.driver
            except Exception as exc:
                self.chat.addItem(f"التحكم المحلي مش متاح: {exc}")
                self.driver = None

        def _start_ticker(self) -> None:
            from PySide6.QtCore import QTimer

            self.timer = QTimer(self)
            self.timer.timeout.connect(self.refresh_screen)
            self.timer.start(1200)
            self.pump_timer = QTimer(self)
            self.pump_timer.timeout.connect(self.pump)
            self.pump_timer.start(300)

        def refresh_screen(self) -> None:
            if self.driver is None:
                return
            try:
                data = self.driver.screenshot()
            except Exception:
                return
            pix = QPixmap()
            if pix.loadFromData(data, "PNG"):
                self.screen.setPixmap(pix.scaled(self.screen.size(), Qt.KeepAspectRatio,
                                                 Qt.SmoothTransformation))

        def snap_now(self) -> None:
            self.refresh_screen()
            self.chat.addItem("صورة للشاشة اتاخدت.")

        # ------------------------------------------------------------ actions
        def on_stop(self) -> None:
            self.agent.panic()
            self.chat.addItem("وقفت فورًا.")

        def on_send(self) -> None:
            text = self.input.text().strip()
            if not text:
                return
            self.input.clear()
            self.chat.addItem(f"أنت: {text}")
            if not SERVER_URL:
                self.chat.addItem("كيميت: مفيش اتصال بالسيرفر دلوقتي، فمش هرد. شغال محليًا بس.")
                return
            threading.Thread(target=self._ask_server, args=(text,), daemon=True).start()

        def _ask_server(self, text: str) -> None:
            try:
                import httpx

                response = httpx.post(f"{SERVER_URL}/api/desktop/plan",
                                      json={"text": text}, timeout=30)
                response.raise_for_status()
                payload = response.json()
            except Exception as exc:
                self._queue.put(("say", f"كيميت: مقدرتش أوصل للسيرفر ({type(exc).__name__})."))
                return
            self._queue.put(("say", f"كيميت: {payload.get('reply', 'تمام.')}"))
            steps = payload.get("steps") or []
            if steps:
                try:
                    parsed = desktop.plan_from_json(steps, max_steps=10)
                except ValueError as exc:
                    self._queue.put(("say", f"كيميت: الخطة مرفوضة ({exc})."))
                    return
                self._queue.put(("plan", parsed))

        def run_plan(self, steps: list[desktop.Step]) -> None:
            if self.driver is None:
                self.chat.addItem("مش هينفع أنفّذ: التحكم المحلي مش متاح.")
                return
            self.agent.reset()
            for step in steps:
                if desktop.looks_sensitive(step):
                    answer = QMessageBox.question(
                        self, "موافقة مطلوبة",
                        f"{step.describe()}\n\nتنفّذها؟",
                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
                    )
                    if answer != QMessageBox.Yes:
                        self.chat.addItem(f"اتخطّت: {step.describe()}")
                        continue
                    self._approvals.add(step.ident)
            result = self.agent.run(steps, approvals=self._approvals)
            for log in result.steps:
                icon = "تم" if log.ok else ("موافقة" if log.status == "needs_approval" else "خطأ")
                self.steps_list.addItem(f"[{icon}] {log.index}. {log.action} — {log.note}")
                if log.screenshot_path:
                    self.steps_list.addItem(f"     صورة: {log.screenshot_path}")
            self.chat.addItem(f"كيميت: {result.line()}")
            self._approvals.clear()

        # -------------------------------------------------------------- pump
        def pump(self) -> None:
            while not self._queue.empty():
                kind, value = self._queue.get_nowait()
                if kind == "say":
                    self.chat.addItem(value)
                elif kind == "plan":
                    self.run_plan(value)

    return Window


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.RightToLeft)
    window_cls = build_window()
    window = window_cls()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
