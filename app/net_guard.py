"""Refuse to fetch an address that is not on the public internet.

Every URL that reaches a fetch in this app came from a search result, a page,
or a model: none of them is trusted to name a destination. The machine this
runs on has a metadata service, a loopback interface and a private network,
and a page that says "fetch 169.254.169.254" must not be obeyed.

The rule is the simple one: the address has to be globally routable, checked
on the literal host and again on every address the name resolves to, because
a public name can point inside.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx


class BlockedAddress(ValueError):
    """The URL does not name a public destination."""


class ResolverTimeout(RuntimeError):
    """The name lookup took too long. Not a refusal: nothing was decided."""


_BLOCKED_NAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata",
        "metadata.google.internal",
        "metadata.goog",
        "instance-data",
        "169.254.169.254",
    }
)

_BLOCKED_SUFFIXES = (".localhost", ".internal", ".local", ".home.arpa")

_ALLOWED_SCHEMES = frozenset({"http", "https"})


def _public(address: ipaddress._BaseAddress) -> bool:
    """Globally routable only: no private, loopback, link-local or reserved."""
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return bool(address.is_global)


# A name that does not resolve must not hold a reply open: the lookup is
# bounded, and a host we have already judged is remembered.
RESOLVE = True
RESOLVE_TIMEOUT = 1.5
_RESOLVED: dict[str, bool] = {}
_MAX_RESOLVED = 512


async def _resolve(host: str) -> list[ipaddress._BaseAddress]:
    loop = asyncio.get_running_loop()
    infos = await asyncio.wait_for(
        loop.getaddrinfo(host, None, type=socket.SOCK_STREAM),
        timeout=RESOLVE_TIMEOUT,
    )
    found: list[ipaddress._BaseAddress] = []
    for info in infos:
        try:
            found.append(ipaddress.ip_address(info[4][0]))
        except ValueError:  # pragma: no cover - the OS returned nonsense
            continue
    return found


async def assert_public_url(url: str) -> str:
    """Return the URL when it is public, raise BlockedAddress otherwise."""
    if not isinstance(url, str) or not url:
        raise BlockedAddress("empty url")

    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in _ALLOWED_SCHEMES:
        raise BlockedAddress(f"scheme {parts.scheme or 'none'} is not allowed")

    host = (parts.hostname or "").strip().rstrip(".").lower()
    if not host:
        raise BlockedAddress("no host")
    if host in _BLOCKED_NAMES or host.endswith(_BLOCKED_SUFFIXES):
        raise BlockedAddress("name is not on the public internet")

    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None

    if literal is not None:
        if not _public(literal):
            raise BlockedAddress("address is not on the public internet")
        return url

    if not RESOLVE:
        # Offline suites: the literal checks above still run, the lookup is
        # the only thing skipped.
        return url

    remembered = _RESOLVED.get(host)
    if remembered is False:
        raise BlockedAddress("name points inside the network")

    try:
        addresses = await _resolve(host)
    except asyncio.TimeoutError as exc:
        raise ResolverTimeout("name lookup timed out") from exc
    except (OSError, UnicodeError) as exc:
        raise BlockedAddress("name does not resolve") from exc

    if not addresses:
        raise BlockedAddress("name does not resolve")
    for address in addresses:
        if not _public(address):
            if len(_RESOLVED) < _MAX_RESOLVED:
                _RESOLVED[host] = False
            raise BlockedAddress("name points inside the network")

    if len(_RESOLVED) < _MAX_RESOLVED:
        _RESOLVED[host] = True
    return url


MAX_REDIRECTS = 5
_REDIRECT_CODES = frozenset({301, 302, 303, 307, 308})


async def get_public(
    client: "httpx.AsyncClient",
    url: str,
    *,
    headers: dict[str, str] | None = None,
    max_hops: int = MAX_REDIRECTS,
) -> "httpx.Response":
    """GET a public address, checking every hop before it is taken.

    follow_redirects=True asks the next address before anything looks at it:
    a public page answering 302 to the metadata service has already been
    fetched, and its body is in memory, by the time the response URL is
    checked. This asks each Location first and refuses the ones that are not
    public, so the request that a page asks for is never made.
    """
    current = url
    for _ in range(max(1, max_hops) + 1):
        await assert_public_url(current)
        response = await client.get(
            current, headers=headers, follow_redirects=False
        )
        if response.status_code not in _REDIRECT_CODES:
            return response
        location = response.headers.get("location")
        if not location:
            return response
        current = urljoin(current, location)
    raise BlockedAddress("too many redirects")


async def post_public(
    client: "httpx.AsyncClient",
    url: str,
    *,
    data: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    max_hops: int = MAX_REDIRECTS,
) -> "httpx.Response":
    """POST a public address, checked before the request is made.

    Same rule as get_public: the destination has to be globally routable. No
    redirect is followed here, because a POST that redirects is a different
    request and a search box has no business chasing it.
    """
    await assert_public_url(url)
    return await client.post(url, data=data, headers=headers, follow_redirects=False)


def _short_ipv4(host: str):
    """«127.1» و«10.1.2» عناوين IPv4 مختصرة: المتصفح بيفهمها، فلازم الحارس يفهمها.

    الصيغة: آخر جزء بياخد الأوكتيتات الباقية — «127.1» = 127.0.0.1،
    «10.1.2» = 10.1.0.2 — والأجزاء بتنفع عشري أو ست عشري (0x7f) أو ثماني
    (0177)، والرقم الواحد ٣٢ بت (2130706433) عنوان برضه. من غير كده
    «http://127.1/» بيعدّي كأنه اسم نطاق.
    """
    # inet_aton بيقبل كمان ست عشري (0x7f) وثماني (0177) ورقم واحد ٣٢ بت
    # (2130706433 = 127.0.0.1). المتصفح بيفهمهم كلهم، فالحارس لازم يفهمهم
    # برضه — وإلا الشكل التاني من نفس الثغرة بيعدّي.
    parts = host.split(".")
    if not 1 <= len(parts) <= 4 or not all(parts):
        return None
    numbers: list[int] = []
    for part in parts:
        try:
            if part[:2].lower() == "0x":
                numbers.append(int(part, 16))
            elif len(part) > 1 and part[0] == "0" and part.isdigit():
                numbers.append(int(part, 8))
            elif part.isdigit():
                numbers.append(int(part, 10))
            else:
                return None
        except ValueError:
            return None
    if any(number < 0 for number in numbers):
        return None
    if len(numbers) == 1:
        value = numbers[0]
        if value > 0xFFFFFFFF:
            return None
        numbers = [(value >> 24) & 0xFF, (value >> 16) & 0xFF,
                   (value >> 8) & 0xFF, value & 0xFF]
    else:
        head, last = numbers[:-1], numbers[-1]
        if any(number > 255 for number in head):
            return None
        remaining = 4 - len(head)
        if last >= 256 ** remaining:
            return None
        numbers = head + [(last >> (8 * (remaining - 1 - index))) & 0xFF
                          for index in range(remaining)]
    try:
        return ipaddress.ip_address(".".join(str(number) for number in numbers))
    except ValueError:
        return None


def is_public_http(url: str) -> bool:
    """A cheap check with no DNS: http(s) and not an obvious internal host.

    Used where the caller cannot wait for a lookup, such as a link printed at
    the end of a reply. The fetching paths use assert_public_url instead.
    """
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return False
    if parts.scheme.lower() not in _ALLOWED_SCHEMES:
        return False
    host = (parts.hostname or "").strip().rstrip(".").lower()
    if not host:
        return False
    if host in _BLOCKED_NAMES or host.endswith(_BLOCKED_SUFFIXES):
        return False
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        shorthand = _short_ipv4(host)
        if shorthand is not None:
            return _public(shorthand)
        # A single-label name ("http://intranet/x") is a host on some private
        # network, not a link he could click from the internet.
        return "." in host
    return _public(literal)
