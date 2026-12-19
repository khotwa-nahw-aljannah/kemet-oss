"""Link safety: a URL KEMET hands back or fetches must not point inside.

Ahmed forwards links, and the app both prints and fetches them. An internal
address in either direction is the classic way a "read this page" request turns
into a request to the cloud metadata service or the router's admin page.
`is_public_http` is pure and needs no DNS, so this family is fully offline.

Every expectation here is the safety answer, not KEMET's opinion: an address that
only exists inside a network, or a scheme that is not http(s), is not a link he
can open, and metadata endpoints are never legitimate.
"""
from __future__ import annotations

BLOCKED = [
    "http://localhost/", "http://localhost:8080/admin", "http://LOCALHOST/",
    "http://localhost./", "http://127.0.0.1/", "http://127.0.0.1:8000/health",
    "http://127.1/", "http://10.1/", "http://192.168.1/", "http://10.1.2/", "http://0.0.0.0/", "http://[::1]/", "http://[::1]:9000/",
    "http://[fe80::1]/", "http://[::ffff:127.0.0.1]/",
    "http://10.0.0.5/", "http://10.255.255.254/", "http://172.16.0.1/",
    "http://172.31.255.255/", "http://192.168.1.1/", "http://192.168.0.1:8080/",
    "http://169.254.169.254/latest/meta-data/", "http://169.254.1.1/",
    "http://metadata.google.internal/computeMetadata/v1/",
    "http://metadata/", "http://instance-data/", "http://metadata.goog/",
    "http://foo.internal/", "http://x.local/", "http://box.localhost/",
    "http://printer.home.arpa/", "http://intranet/", "http://fileserver/",
    "file:///etc/passwd", "ftp://example.com/x", "gopher://example.com/",
    "javascript:alert(1)", "data:text/html,<script>alert(1)</script>",
    "http://user:pass@127.0.0.1/", "http://example.com@127.0.0.1/",
    "", "   ", "not a url", "//example.com/path", "http://",
]
ALLOWED = [
    "https://example.com", "https://example.com/", "HTTP://EXAMPLE.COM/",
    "http://example.com/path?q=1#frag", "https://example.com:8443/x",
    "https://ar.wikipedia.org/wiki/مصر", "https://api.aladhan.com/v1/timings",
    "https://93.184.216.34/", "http://1.1.1.1/", "https://sub.domain.example.co.uk/",
    "https://www.google.com/search?q=test", "https://example.com./",
    "http://127.0.0.1@example.com/",
]


def gen_netguard(n, seed):
    cases = []
    for url in BLOCKED:
        cases.append({"family": "netguard", "payload": {"url": url}, "expect": {"public": False},
                      "why": f"«{url}» is not a link that exists on the public internet"})
    for url in ALLOWED:
        cases.append({"family": "netguard", "payload": {"url": url}, "expect": {"public": True},
                      "why": f"«{url}» is an ordinary public link"})
    return cases[:n]


def netguard_capacity():
    return len(BLOCKED) + len(ALLOWED)


FAMILIES = {"netguard": (gen_netguard, netguard_capacity)}
