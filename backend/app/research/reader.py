"""Read one web page safely and turn it into plain text.

Safety rules, because the address comes from a language model that reads untrusted pages:

- only http and https, ports 80 and 443, no user names or passwords in the address;
- the host is resolved here and every address must be public: private, loopback,
  link-local (169.254.169.254, the cloud metadata address, included), multicast,
  reserved and unspecified addresses are refused, also when wrapped in IPv6;
- the connection goes to the address we checked (the host name is kept for the
  Host header and for TLS), so the name cannot resolve to something else later;
- redirects are followed by hand, at most five, and each new address is checked again;
- at most 2 MB, only text/html and text/plain, and one deadline for the whole read;
- no proxies from the environment, no cookies, a generic User-Agent.

The HTML is turned into text with the standard library: scripts, styles, menus,
headers and footers are dropped where they can be recognised; headings, paragraphs,
list items and table rows are kept, one per line.
"""

from __future__ import annotations

import codecs
import ipaddress
import re
import socket
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

from app.config import get_settings
from app.research.search import USER_AGENT

MAX_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 5
PORTS = {"http": 80, "https": 443}
TEXT_TYPES = {"text/html", "application/xhtml+xml", "text/plain"}
_NAT64 = ipaddress.ip_network("64:ff9b::/96")


class ReadError(Exception):
    """The page could not be read. `refused`: blocked by a safety rule, not a network failure."""

    def __init__(self, message: str, refused: bool = False):
        super().__init__(message)
        self.message = message
        self.refused = refused


@dataclass(frozen=True)
class Page:
    url: str  # after redirects
    title: str
    text: str
    truncated: bool = False


# ---------------------------------------------------------------- address checks


def _resolve(host: str, port: int) -> list[str]:
    """Every address the host name resolves to. Tests replace this."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as error:
        raise ReadError(f"The site's name could not be resolved ({type(error).__name__}).")
    return [info[4][0] for info in infos]


def is_public(address: str) -> bool:
    """Whether an IP address is a public one we may connect to."""
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.teredo:
            return False
        embedded = ip.ipv4_mapped or ip.sixtofour
        if embedded is None and ip in _NAT64:
            embedded = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if embedded is not None:
            ip = embedded
    blocked = (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )
    return ip.is_global and not blocked


@dataclass(frozen=True)
class _Target:
    url: str
    scheme: str
    host: str  # ASCII (IDNA) form
    port: int
    path: str  # path and query


def _target(url: str) -> _Target:
    """Check the form of an address. Raises ReadError(refused=True)."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError:
        raise ReadError("The address is not valid.", refused=True) from None
    scheme = parts.scheme.lower()
    if scheme not in PORTS:
        raise ReadError("Only http and https addresses can be read.", refused=True)
    if parts.username or parts.password:
        raise ReadError("Addresses with a user name or password are not read.", refused=True)
    if not parts.hostname:
        raise ReadError("The address has no host.", refused=True)
    port = port or PORTS[scheme]
    if port not in PORTS.values():
        raise ReadError("Only the standard web ports (80, 443) are allowed.", refused=True)
    try:
        host = parts.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ReadError("The host name is not valid.", refused=True) from None
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    return _Target(url=url.strip(), scheme=scheme, host=host, port=port, path=path)


def _public_address(target: _Target) -> str:
    addresses = _resolve(target.host, target.port)
    if not addresses:
        raise ReadError("The site's name could not be resolved.")
    if not all(is_public(a) for a in addresses):
        raise ReadError(
            "This address points to a private or reserved network and is not read.", refused=True
        )
    return addresses[0].split("%")[0]


# ---------------------------------------------------------------- fetching


def _client(timeout: float) -> httpx.Client:
    """The HTTP client for one hop. Tests replace it with one on a fake transport."""
    return httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False)


def _request(http: httpx.Client, target: _Target, address: str) -> httpx.Request:
    """A GET to the checked address, with the real host name for Host and TLS."""
    ip_host = f"[{address}]" if ":" in address else address
    default = PORTS[target.scheme] == target.port
    netloc = ip_host if default else f"{ip_host}:{target.port}"
    path, _, query = target.path.partition("?")
    pinned = urlunsplit((target.scheme, netloc, path, query, ""))
    headers = {
        "Host": target.host if default else f"{target.host}:{target.port}",
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
        "Accept-Language": "uz,ru;q=0.9,en;q=0.5",
    }
    extensions = {"sni_hostname": target.host} if target.scheme == "https" else {}
    return http.build_request("GET", pinned, headers=headers, extensions=extensions)


def fetch(url: str, timeout: float, max_bytes: int = MAX_BYTES) -> tuple[str, str, bytes, str]:
    """(final url, content type, body, charset) of a text page. Raises ReadError."""
    deadline = time.monotonic() + timeout
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        target = _target(current)
        address = _public_address(target)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ReadError("The page took too long to load.")
        try:
            with _client(remaining) as http:
                response = http.send(_request(http, target, address), stream=True)
                try:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get("location", "").strip()
                        if not location:
                            raise ReadError("The site redirected without an address.")
                        current = urljoin(target.url, location)
                        continue
                    if not 200 <= response.status_code < 300:
                        raise ReadError(f"The site answered HTTP {response.status_code}.")
                    kind, _, params = response.headers.get("content-type", "").partition(";")
                    kind = kind.strip().lower()
                    if kind not in TEXT_TYPES:
                        raise ReadError(
                            f"Not a text page ({kind or 'no content type'}).", refused=True
                        )
                    declared = response.headers.get("content-length", "")
                    if declared.isdigit() and int(declared) > max_bytes:
                        raise ReadError("The page is larger than 2 MB.", refused=True)
                    body = bytearray()
                    for chunk in response.iter_bytes():
                        body += chunk
                        if len(body) > max_bytes:
                            raise ReadError("The page is larger than 2 MB.", refused=True)
                        if time.monotonic() > deadline:
                            raise ReadError("The page took too long to load.")
                    match = re.search(r"charset=[\"']?([\w.:-]+)", params, re.IGNORECASE)
                    return target.url, kind, bytes(body), match.group(1) if match else ""
                finally:
                    response.close()
        except httpx.TimeoutException:
            raise ReadError("The page took too long to load.") from None
        except httpx.HTTPError as error:
            raise ReadError(f"The site could not be reached ({type(error).__name__}).") from None
    raise ReadError("The site redirected too many times.")


def _decode(body: bytes, charset: str) -> str:
    if not charset:
        head = body[:4096].decode("ascii", errors="ignore")
        match = re.search(r"<meta[^>]+charset=[\"']?([\w.:-]+)", head, re.IGNORECASE)
        charset = match.group(1) if match else "utf-8"
    try:
        codecs.lookup(charset)
    except LookupError:
        charset = "utf-8"
    return body.decode(charset, errors="replace")


# ---------------------------------------------------------------- HTML to text

# Never content: dropped with everything inside them.
_DROP = {
    "script", "style", "noscript", "template", "svg", "canvas", "iframe", "object",
    "nav", "footer", "aside", "form", "button", "select", "textarea", "dialog",
}  # fmt: skip
# Page chrome, recognised by role or by a word in the class or id. Not "menu": a cafe's
# menu with prices is exactly what research wants; site menus sit in <nav> or role=navigation.
_DROP_ROLES = {"navigation", "banner", "contentinfo", "search", "menu", "menubar", "dialog"}
_DROP_WORDS = {
    "nav", "navbar", "navigation", "footer", "breadcrumb", "breadcrumbs", "cookie", "cookies",
    "share", "social", "sidebar", "advert", "ads", "popup", "modal", "subscribe", "comments",
}  # fmt: skip
_VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
    "source", "track", "wbr",
}  # fmt: skip
_BLOCKS = {
    "p", "div", "section", "article", "main", "header", "li", "ul", "ol", "dl", "dt", "dd",
    "tr", "table", "thead", "tbody", "blockquote", "pre", "figure", "figcaption", "address",
    "h1", "h2", "h3", "h4", "h5", "h6", "br", "hr", "caption", "time",
}  # fmt: skip
_CELLS = {"td", "th"}
_MAIN = {"main", "article"}
_WORD_SPLIT = re.compile(r"[\s_-]+")


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self._skip: list[str] = []  # the tag that opened the dropped part, and nested ones
        self._main_depth = 0
        self._header_outside_main = 0
        self.lines: list[tuple[str, bool]] = []  # (line, inside main or article)
        self._line: list[str] = []
        self._prefix = ""
        self._cells = 0

    def _flush(self) -> None:
        text = " ".join("".join(self._line).split())
        if text:
            self.lines.append((self._prefix + text, self._main_depth > 0))
        self._line = []
        self._prefix = ""
        self._cells = 0

    def _drops(self, tag: str, attrs) -> bool:
        if tag in _DROP:
            return True
        if tag == "header" and self._main_depth == 0:
            return True  # the site's header; an article's own header is kept
        values = dict(attrs)
        if (values.get("role") or "").lower() in _DROP_ROLES:
            return True
        if "hidden" in values or values.get("aria-hidden") == "true":
            return True
        words = set(_WORD_SPLIT.split(f"{values.get('class') or ''} {values.get('id') or ''}"))
        return bool({w.lower() for w in words} & _DROP_WORDS)

    def handle_starttag(self, tag, attrs):
        if self._skip:
            if tag == self._skip[0] and tag not in _VOID:
                self._skip.append(tag)
            return
        if tag == "title":
            self._in_title = True
            return
        if tag not in _VOID and self._drops(tag, attrs):
            self._skip.append(tag)
            return
        if tag in _BLOCKS:
            self._flush()
        if tag in _MAIN:
            self._main_depth += 1
        if tag in _CELLS:
            if self._cells:
                self._line.append(" | ")
            self._cells += 1
        elif tag == "li":
            self._prefix = "- "
        elif len(tag) == 2 and tag[0] == "h" and tag[1] in "123456":
            self._prefix = "#" * int(tag[1]) + " "

    def handle_endtag(self, tag):
        if self._skip:
            if tag == self._skip[0]:
                self._skip.pop()
            return
        if tag == "title":
            self._in_title = False
            return
        if tag in _BLOCKS:
            self._flush()
        if tag in _MAIN and self._main_depth:
            self._main_depth -= 1

    def handle_startendtag(self, tag, attrs):
        if not self._skip and tag in ("br", "hr"):
            self._flush()

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self._line.append(data)

    def close(self):
        super().close()
        self._flush()


def html_to_text(html: str) -> tuple[str, str]:
    """(title, text) of an HTML page."""
    parser = _TextParser()
    parser.feed(html)
    parser.close()
    inside = [line for line, main in parser.lines if main]
    # Prefer the main part of the page when it holds the substance.
    lines = inside if sum(len(x) for x in inside) >= 400 else [x for x, _ in parser.lines]
    out: list[str] = []
    for line in lines:
        if not out or out[-1] != line:
            out.append(line)
    return " ".join(parser.title.split()), "\n".join(out)


def plain_text(text: str) -> str:
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def cap(text: str, limit: int) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    cut = text.rfind("\n", 0, limit)
    return text[: cut if cut > limit // 2 else limit].rstrip(), True


def read(url: str, max_chars: int | None = None, timeout: float | None = None) -> Page:
    """Fetch a page and return its readable text. Raises ReadError."""
    settings = get_settings()
    max_chars = max_chars or settings.research_page_chars
    final, kind, body, charset = fetch(url, timeout or settings.research_timeout_seconds)
    decoded = _decode(body, charset)
    if kind == "text/plain":
        title, text = "", plain_text(decoded)
    else:
        title, text = html_to_text(decoded)
    if not text.strip():
        raise ReadError("The page has no readable text (it may need JavaScript).")
    text, truncated = cap(text, max_chars)
    return Page(url=final, title=title[:200], text=text, truncated=truncated)
