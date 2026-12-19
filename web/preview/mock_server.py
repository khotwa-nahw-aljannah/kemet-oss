"""سيرفر معاينة: بيخدم web/ وبيرد على /api ببيانات وهمية.

مش جزء من التطبيق — بيستخدم بس عشان ناخد screenshots من الـrender الحقيقي
(app.js و styles.css و index.html زي ما هما) من غير السيرفر والباك-إند.

    python3 web/preview/mock_server.py 8765 [root]
"""
import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)

THEMES = json.load(open(os.path.join(WEB, "themes.fixture.json"), encoding="utf-8"))

CONVERSATIONS = [
    {
        "id": "conv-nahw",
        "title": "إعراب الفاعل في سورة البقرة",
        "kind": "app",
        "provider": "app",
        "unified": False,
        "channels": [],
        "last_message": {"text": "الفاعل مرفوع وعلامة رفعه الضمة الظاهرة"},
    },
    {
        "id": "conv-plan",
        "title": "خطة مراجعة النحو قبل الامتحان",
        "kind": "app",
        "provider": "app",
        "unified": False,
        "channels": [],
        "last_message": {"text": "قسمتها على ٤ أيام، وأثقل يوم السبت"},
    },
    {
        "id": "conv-ki",
        "title": "كيمياء: التفاعلات العضوية",
        "kind": "app",
        "provider": "app",
        "unified": False,
        "channels": [],
        "last_message": {"text": "الألكانات بتتفاعل بالاستبدال مش بالإضافة"},
    },
    {
        "id": "conv-fiqh",
        "title": "مراجعة الفقه: باب الطهارة",
        "kind": "app",
        "provider": "app",
        "unified": False,
        "channels": [],
        "last_message": {"text": "الأسئلة اللي غلطت فيها اتجمعت في دفتر الأخطاء"},
    },
    {
        "id": "conv-telegram",
        "title": "أستاذ محمد — تليجرام",
        "kind": "chat",
        "provider": "telegram",
        "unified": True,
        "channels": [{"provider": "telegram"}, {"provider": "whatsapp"}],
        "last_message": {"text": "الواجب بكرة الصفحة ٤٢"},
    },
    {
        "id": "conv-wa",
        "title": "محمد — واتساب",
        "kind": "chat",
        "provider": "whatsapp",
        "unified": False,
        "channels": [{"provider": "whatsapp"}],
        "last_message": {"text": "هتيجي الدرس النهاردة؟"},
    },
]

APP_MESSAGES = {
    "conv-nahw": [
        {"id": "m1", "direction": "inbound", "body": "إعراب: «الطالبُ المجتهدُ نجحَ»", "status": "sent"},
        {
            "id": "m2",
            "direction": "outbound",
            "body": "الطالبُ: مبتدأ مرفوع، وعلامة رفعه الضمة الظاهرة على آخره.\nالمجتهدُ: نعت مرفوع، وعلامة رفعه الضمة الظاهرة.\nنجحَ: فعل ماضٍ مبني على الفتح، والفاعل ضمير مستتر تقديره «هو».\nوالجملة الفعلية «نجحَ» في محل رفع خبر المبتدأ.",
            "status": "sent",
        },
        {"id": "m3", "direction": "inbound", "body": "وإعراب «المجتهدُ» ليه نعت مش بدل؟", "status": "sent"},
        {
            "id": "m4",
            "direction": "outbound",
            "body": "لأنه بيوصف الاسم اللي قبله ويتبعه في الإعراب من غير ما يكون هو المقصود بالحكم؛ البدل بيبقى هو المقصود. المصدر: شرح ابن عقيل على الألفية، باب النعت.",
            "status": "sent",
        },
    ],
    "conv-ki": [
        {"id": "k1", "direction": "inbound", "body": "الفرق بين الاستبدال والإضافة في الألكانات؟", "status": "sent"},
        {
            "id": "k2",
            "direction": "outbound",
            "body": "الألكانات روابطها أحادية ومشبعة، فبتتفاعل بالاستبدال (Substitution) مع الهالوجينات في وجود ضوء، مش بالإضافة. المصدر: كتاب الكيمياء للصف الثالث الثانوي، الفصل الرابع.",
            "status": "sent",
        },
    ],
}

STYLES = {
    "style": "normal",
    "styles": [
        {"key": "normal", "label": "عادي"},
        {"key": "exam", "label": "مراجعة امتحان"},
        {"key": "short", "label": "مختصر"},
    ],
}


class Handler(SimpleHTTPRequestHandler):
    web_root = WEB

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=Handler.web_root, **kwargs)

    def log_message(self, *args):
        pass

    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/auth/me":
            return self._json({"id": "u1", "email": "ahmed@example.com", "display_name": "أحمد"})
        if path == "/api/conversations":
            return self._json({"items": CONVERSATIONS})
        if path == "/api/appearance":
            return self._json({
                "themes": THEMES["themes"],
                "default": THEMES["default"],
                "current": {"palette": "cleopatra_royal", "mode": "dark"},
            })
        if path == "/api/persona":
            return self._json(STYLES)
        if path.startswith("/api/app-conversations/") and path.endswith("/messages"):
            cid = path.split("/")[3]
            return self._json({"items": APP_MESSAGES.get(cid, APP_MESSAGES["conv-nahw"])})
        if path.startswith("/api/conversations/") and path.endswith("/messages"):
            cid = path.split("/")[3]
            return self._json({"items": [
                {"id": "x1", "direction": "inbound", "body": "الواجب بكرة الصفحة ٤٢", "status": "delivered",
                 "created_at": "2026-12-16T06:10:00+02:00", "provider": "telegram"},
                {"id": "x2", "direction": "outbound", "body": "تمام، هبعتهولك قبل الفجر", "status": "sent",
                 "created_at": "2026-12-16T06:12:00+02:00", "provider": "telegram"},
            ]})
        if path == "/api/status":
            return self._json({
                "worker": {"running": True},
                "brain": {"on": True},
                "telegram": {"connected": True},
                "whatsapp": {"connected": True},
            })
        if path == "/api/brain/status":
            return self._json({"enabled": True, "model": "llama-3.3-70b", "provider": "groq"})
        if path == "/api/briefing":
            return self._json({
                "summary": "٣ محادثات جديدة، ورد واحد مستني موافقتك، وتذكير واحد بعد ساعتين.",
                "reminders": [
                    {"message": "مراجعة باب المرفوعات", "next_fire_local": "١٠:٣٠"},
                    {"message": "حل ١٠ مسائل كيمياء", "next_fire_local": "١٩:٠٠"},
                ],
                "drafts_waiting": [
                    {"preview": "تمام يا أستاذ، هبعت الواجب قبل بكرة", "provider": "telegram"},
                ],
                "push": {"enabled": False, "at": "07:30", "recipient_id": None},
            })
        if path in ("/api/contacts/pending", "/api/settings/connections",
                    "/api/reminders", "/api/rings", "/api/memory"):
            return self._json({"items": [], "ok": True})
        if path.startswith("/api/memory"):
            return self._json({"items": []})
        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/app-conversations":
            return self._json({"id": "conv-new", "title": "محادثة جديدة"})
        return self._json({"ok": True})

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    root = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else WEB
    Handler.web_root = root
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("serving", root, "on", port)
    server.serve_forever()


if __name__ == "__main__":
    main()
