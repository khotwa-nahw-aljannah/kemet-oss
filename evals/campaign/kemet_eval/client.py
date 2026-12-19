"""HTTP client for the live KEMET service. No model calls unless chat_stream is used."""
from __future__ import annotations
import json, os, secrets, string, time, urllib.error, urllib.parse, urllib.request

BASE = os.environ.get("KEMET_BASE", "https://<your-deployment>")
ACCT = os.path.expanduser("~/.kemet_campaign_acct.json")


class Resp:
    __slots__ = ("status", "text", "elapsed", "json")

    def __init__(self, status, text, elapsed):
        self.status, self.text, self.elapsed = status, text, elapsed
        try:
            self.json = json.loads(text)
        except Exception:
            self.json = None

    def __repr__(self):
        return f"<Resp {self.status} {self.elapsed:.1f}s {self.text[:80]!r}>"


class Session:
    def __init__(self, base=BASE):
        self.base = base.rstrip("/")
        self.cookies = {}
        self.email = None

    @property
    def cookie(self):
        return "; ".join(f"{k}={v}" for k, v in self.cookies.items())

    # --- auth -------------------------------------------------------
    def _save(self, pw):
        with open(ACCT, "w") as f:
            json.dump({"email": self.email, "password": pw, "base": self.base}, f)

    def _absorb(self, resp):
        try:
            vals = resp.headers.get_all("Set-Cookie") or []
        except Exception:
            vals = []
        for v in vals:
            pair = v.split(";")[0]
            if "=" in pair:
                k, val = pair.split("=", 1)
                self.cookies[k.strip()] = val.strip()

    def _open(self, req, timeout):
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode("utf-8", "replace")
                self._absorb(r)
                return Resp(r.status, body, time.time() - t0)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            self._absorb(e)
            return Resp(e.code, body, time.time() - t0)
        except Exception as e:  # timeout, connection reset
            return Resp(0, f"__transport_error__: {type(e).__name__}: {e}", time.time() - t0)

    def register(self, display_name="Campaign Test"):
        pw = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(18)) + "#9a"
        self.email = f"campaign-test-{secrets.token_hex(4)}@example.com"
        r = self.post("/auth/register", {"email": self.email, "password": pw, "display_name": display_name})
        if r.status in (200, 201):
            self._save(pw)
        return r

    def login(self, email=None, pw=None):
        if email is None:
            st = json.load(open(ACCT))
            email, pw = st["email"], st["password"]
        self.email = email
        return self.post("/auth/login", {"email": email, "password": pw})

    def ensure(self):
        """Reuse the saved account, else register a fresh one."""
        if os.path.exists(ACCT):
            self.login()
            r = self.get("/auth/me")
            if r.status == 200:
                return True
        r = self.register()
        return r.status in (200, 201)

    # --- raw --------------------------------------------------------
    def _req(self, method, path, body=None, params=None, timeout=60):
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        return self._open(urllib.request.Request(url, data=data, headers=headers, method=method), timeout)

    def get(self, path, params=None, timeout=60):
        return self._req("GET", path, None, params, timeout)

    def post(self, path, body=None, timeout=60):
        return self._req("POST", path, body if body is not None else {}, None, timeout)

    # --- service ----------------------------------------------------
    def health(self, timeout=20):
        r = self.get("/health", timeout=timeout)
        return r.json or {}

    def commit(self, timeout=20):
        return str(self.health(timeout).get("commit", ""))[:12]

    def tool(self, name, payload=None, timeout=90):
        return self.post(f"/api/tools/{name}", payload or {}, timeout=timeout)

    def chat_stream(self, message, conversation_id=None, timeout=90):
        """POST /api/chat/stream and collect SSE frames. Returns dict(text, sources, status, http, elapsed)."""
        body = {"message": message}
        if conversation_id:
            body["conversation_id"] = conversation_id
        url = self.base + "/api/chat/stream"
        headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        t0 = time.time()
        text_parts, sources, status, http = [], [], None, 0
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                http = r.status
                self._absorb(r)
                for raw in r:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        obj = json.loads(payload)
                    except Exception:
                        continue
                    if "delta" in obj:
                        text_parts.append(str(obj["delta"]))
                    if "sources" in obj:
                        sources = obj["sources"]
                    if "status" in obj:
                        status = obj["status"]
        except urllib.error.HTTPError as e:
            http = e.code
            text_parts.append(e.read().decode("utf-8", "replace"))
        except Exception as e:
            return {"text": "", "sources": [], "status": f"transport_error:{type(e).__name__}",
                    "http": 0, "elapsed": time.time() - t0}
        return {"text": "".join(text_parts), "sources": sources, "status": status,
                "http": http, "elapsed": time.time() - t0}


def stable_commit(session, need_minutes=3.0, interval=20.0, max_wait=600.0, log=print):
    """Return the commit only once it has been unchanged for need_minutes (spec: 3 min)."""
    t0 = time.time()
    first, since = None, None
    while time.time() - t0 < max_wait:
        c = session.commit()
        now = time.time()
        if not c:
            first, since = None, None
        elif c != first:
            first, since = c, now
            log(f"[gate] commit {c} seen")
        elif now - since >= need_minutes * 60:
            log(f"[gate] commit {c} stable for {need_minutes:g} min")
            return c
        time.sleep(interval)
    return None
