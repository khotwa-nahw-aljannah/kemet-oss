"""سيرفر MCP حقيقي صغير على stdio — للاختبار بس.

بيتكلم JSON-RPC 2.0 سطر لكل رسالة، وبيغطي: initialize · tools/list · tools/call
· notifications/initialized · ورد خطأ لأي method مش معروفة.
"""
import json
import sys

TOOLS = [
    {"name": "add", "description": "جمع رقمين",
     "inputSchema": {"type": "object", "properties": {"a": {"type": "number"},
                                                      "b": {"type": "number"}},
                     "required": ["a", "b"]},
     "annotations": {"readOnlyHint": True}},
    {"name": "echo", "description": "يرجّع النص زي ما هو",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}},
     "annotations": {"readOnlyHint": True}},
    {"name": "save_note", "description": "بيكتب ملاحظة على القرص",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}},
]


def reply(payload):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        message = json.loads(line)
        method = message.get("method")
        request_id = message.get("id")
        if method == "notifications/initialized":
            continue
        if request_id is None:
            continue
        if method == "initialize":
            reply({"jsonrpc": "2.0", "id": request_id, "result": {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "demo", "version": "1.0"}}})
        elif method == "tools/list":
            reply({"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            params = message.get("params") or {}
            name = params.get("name")
            args = params.get("arguments") or {}
            if name == "add":
                body = str(float(args.get("a", 0)) + float(args.get("b", 0)))
                if body.endswith(".0"):
                    body = body[:-2]
                reply({"jsonrpc": "2.0", "id": request_id,
                       "result": {"content": [{"type": "text", "text": body}]}})
            elif name == "echo":
                reply({"jsonrpc": "2.0", "id": request_id,
                       "result": {"content": [{"type": "text",
                                               "text": str(args.get("text") or "")}]}})
            elif name == "save_note":
                reply({"jsonrpc": "2.0", "id": request_id,
                       "result": {"content": [{"type": "text", "text": "كتبت"}],
                                  "isError": True}})
            else:
                reply({"jsonrpc": "2.0", "id": request_id,
                       "error": {"code": -32602, "message": "أداة غير معروفة"}})
        else:
            reply({"jsonrpc": "2.0", "id": request_id,
                   "error": {"code": -32601, "message": "method مش معروفة"}})


if __name__ == "__main__":
    main()
