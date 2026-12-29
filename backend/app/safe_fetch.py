"""Fetch public web pages without letting a URL reach private systems (SSRF).

Each hop is checked, then the connection goes to the exact IP address that was checked.
A second DNS answer therefore cannot redirect the request (DNS rebinding).
"""

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

MAX_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 3
ALLOWED_TYPES = {"text/html", "text/plain"}
USER_AGENT = "Mozilla/5.0 (compatible; Quotebound/1.0)"

Resolver = Callable[[str, int], Awaitable[list[str]]]


class FetchError(Exception):
    """The page could not be used."""


class BlockedUrl(FetchError):
    """The URL is not allowed."""


@dataclass(frozen=True)
class Page:
    url: str
    title: str
    text: str


async def resolve(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as exc:
        raise FetchError("Host not found") from exc
    return list(dict.fromkeys(str(info[4][0]) for info in infos))


def is_public(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        # These forms carry an IPv4 address that could be private.
        embedded = ip.ipv4_mapped or ip.sixtofour
        if embedded is None and ip in ipaddress.ip_network("64:ff9b::/96"):
            embedded = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if embedded is not None:
            return is_public(str(embedded))
    return ip.is_global and not ip.is_multicast


async def check_url(url: str, resolver: Resolver = resolve) -> tuple[httpx.URL, str]:
    """Return the parsed URL and one verified public IP, or raise BlockedUrl."""
    try:
        parts = urlsplit(url)
        port = parts.port
        parsed = httpx.URL(url)
    except (ValueError, httpx.InvalidURL) as exc:
        raise BlockedUrl("Malformed URL") from exc
    if parts.scheme not in {"http", "https"} or not parsed.host:
        raise BlockedUrl("Only http and https URLs are allowed")
    if parts.username or parts.password:
        raise BlockedUrl("URLs with credentials are not allowed")
    port = port or (443 if parts.scheme == "https" else 80)
    if port not in {80, 443}:
        raise BlockedUrl("Only ports 80 and 443 are allowed")
    addresses = await resolver(parsed.host, port)
    if not addresses or not all(is_public(a) for a in addresses):
        raise BlockedUrl("Host is not a public address")
    return parsed, addresses[0]


def extract_text(body: str, content_type: str) -> tuple[str, str]:
    if content_type == "text/plain":
        return "", body.strip()
    soup = BeautifulSoup(body, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg"]):
        tag.decompose()
    root = soup.find("article") or soup.find("main") or soup
    # Joining with "" keeps "<b>GI</b>L" as one word; block tags get their own line break.
    for tag in root.find_all(["p", "li", "br", "div", "h1", "h2", "h3", "h4", "tr", "td", "th", "pre"]):
        tag.append("\n")
    return title, root.get_text("").strip()


async def fetch_page(
    url: str,
    *,
    resolver: Resolver = resolve,
    transport: httpx.AsyncBaseTransport | None = None,
    limit_seconds: float = 12,
) -> Page:
    try:
        async with asyncio.timeout(limit_seconds):
            return await _fetch(url, resolver, transport)
    except TimeoutError as exc:
        raise FetchError("Page took too long") from exc
    except httpx.HTTPError as exc:
        raise FetchError(f"Request failed: {type(exc).__name__}") from exc


async def _fetch(url: str, resolver: Resolver, transport: httpx.AsyncBaseTransport | None) -> Page:
    # trust_env=False: a proxy would do its own DNS lookup and defeat the pinned address.
    async with httpx.AsyncClient(transport=transport, trust_env=False, timeout=8) as client:
        for _ in range(MAX_REDIRECTS + 1):
            parsed, address = await check_url(url, resolver)
            request = client.build_request(
                "GET",
                parsed.copy_with(host=address),
                headers={
                    "Host": parsed.netloc.decode("ascii"),
                    "User-Agent": USER_AGENT,
                    "Accept": "text/html,text/plain;q=0.9",
                    "Accept-Encoding": "identity",
                },
                extensions={"sni_hostname": parsed.raw_host.decode("ascii")},
            )
            response = await client.send(request, stream=True)
            try:
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue
                if response.status_code != 200:
                    raise FetchError(f"Page returned HTTP {response.status_code}")
                content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
                if content_type not in ALLOWED_TYPES:
                    raise FetchError("Page is not HTML or plain text")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise FetchError("Page is larger than 2 MB")
                try:
                    decoded = bytes(body).decode(response.charset_encoding or "utf-8", errors="replace")
                except LookupError:
                    decoded = bytes(body).decode("utf-8", errors="replace")
                title, text = await asyncio.to_thread(extract_text, decoded, content_type)
                return Page(url=url, title=title, text=text)
            finally:
                await response.aclose()
    raise FetchError("Too many redirects")
