"""A local OpenAI-compatible stub: canned Arabic reply, no network, no key."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

REPLY = ("المبتدأ اسم مرفوع بنبدأ بيه الجملة، والخبر هو اللي بيكمّل المعنى "
         "ويقولنا حاجة عنه. مثال: «الطالبُ مجتهدٌ» — الطالبُ مبتدأ، ومجتهدٌ خبر.")


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        body = json.dumps({
            "choices": [{"message": {"role": "assistant", "content": REPLY},
                         "finish_reason": "stop"}]
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        return


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8152), Handler).serve_forever()
