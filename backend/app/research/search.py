"""Web search through Tavily or a self-hosted SearXNG, with one normalised result shape.

APP_SEARCH_PROVIDER=tavily  needs TAVILY_API_KEY   (https://docs.tavily.com, POST /search)
APP_SEARCH_PROVIDER=searxng needs APP_SEARXNG_URL  (GET /search?format=json; the instance
                            must list `json` under search.formats in its settings.yml)
Anything else, or a missing key or address: web research is off.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.config import get_settings

TAVILY_SEARCH = "https://api.tavily.com/search"
TAVILY_EXTRACT = "https://api.tavily.com/extract"
MAX_RESULTS = 8
MAX_SITES = 10
SNIPPET_CHARS = 400
USER_AGENT = "Mozilla/5.0 (compatible; PageReader/1.0)"

_DOMAIN_RE = re.compile(r"^(?=.{3,253}$)[a-z0-9-]+(?:\.[a-z0-9-]+)+$")


class SearchError(Exception):
    """The search provider could not be used. The message never contains the key."""


@dataclass(frozen=True)
class Result:
    title: str
    url: str
    snippet: str
    published: str | None = None


def provider() -> str | None:
    """The configured search provider, or None when web research is off."""
    settings = get_settings()
    name = (settings.search_provider or "").strip().lower()
    if name == "tavily" and settings.tavily_api_key:
        return "tavily"
    if name == "searxng" and settings.searxng_url:
        return "searxng"
    return None


def enabled() -> bool:
    return provider() is not None


def _client(timeout: float) -> httpx.Client:
    """The HTTP client for one request. Tests replace it with one on a fake transport."""
    return httpx.Client(timeout=timeout, headers={"User-Agent": USER_AGENT})


def clean_sites(sites) -> list[str]:
    """Bare domains from what the model passed ("https://www.olx.uz/x" -> "olx.uz")."""
    out: list[str] = []
    for raw in sites or []:
        if not isinstance(raw, str):
            continue
        text = raw.strip().lower()
        host = urlparse(text).hostname if "://" in text else text.split("/")[0]
        host = (host or "").removeprefix("www.").rstrip(".")
        if _DOMAIN_RE.match(host) and host not in out:
            out.append(host)
    return out[:MAX_SITES]


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def _on_sites(url: str, sites: list[str]) -> bool:
    host = _host(url)
    return any(host == s or host.endswith("." + s) for s in sites)


def _short(text, limit: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _normalise(items, sites: list[str], title="title", snippet="content", date=None) -> list:
    results: list[Result] = []
    seen: set[str] = set()
    for item in items or []:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        # Some engines hand back their own redirect links with no site name in them.
        if not url.startswith(("http://", "https://")) or not _host(url) or url in seen:
            continue
        if sites and not _on_sites(url, sites):
            continue
        seen.add(url)
        published = item.get(date) if date else None
        results.append(
            Result(
                title=_short(item.get(title), 200) or _host(url),
                url=url,
                snippet=_short(item.get(snippet), SNIPPET_CHARS),
                published=str(published)[:32] if published else None,
            )
        )
        if len(results) == MAX_RESULTS:
            break
    return results


def _status_problem(response: httpx.Response, name: str) -> str:
    status = response.status_code
    if status in (401, 403):
        return (
            f"{name} refused the request (HTTP {status}): check the key or the instance settings."
        )
    if status == 429 or status >= 432:
        return f"{name} rate or credit limit reached (HTTP {status})."
    return f"{name} returned HTTP {status}."


def _tavily(query: str, sites: list[str], timeout: float) -> list[Result]:
    payload: dict = {
        "query": query,
        "search_depth": "basic",
        "max_results": MAX_RESULTS,
        "include_answer": False,
        "include_raw_content": False,
        "include_published_date": True,
    }
    if sites:
        payload["include_domains"] = sites
    headers = {"Authorization": f"Bearer {get_settings().tavily_api_key}"}
    try:
        with _client(timeout) as http:
            response = http.post(TAVILY_SEARCH, json=payload, headers=headers)
    except httpx.HTTPError as error:
        raise SearchError(f"Tavily could not be reached ({type(error).__name__}).") from None
    if response.status_code != 200:
        raise SearchError(_status_problem(response, "Tavily"))
    try:
        body = response.json()
    except ValueError:
        raise SearchError("Tavily sent an answer that is not JSON.") from None
    items = body.get("results") if isinstance(body, dict) else None
    return _normalise(items, sites, date="published_date")


def _searxng(query: str, sites: list[str], timeout: float) -> list[Result]:
    base = (get_settings().searxng_url or "").strip().rstrip("/")
    url = base if base.endswith("/search") else base + "/search"
    # SearXNG has no domain filter of its own: the engines read `site:`, and we filter again.
    if sites:
        query = f"{query} " + " OR ".join(f"site:{s}" for s in sites)
    params = {"q": query, "format": "json", "safesearch": "0"}
    try:
        with _client(timeout) as http:
            response = http.get(url, params=params)
    except httpx.HTTPError as error:
        raise SearchError(f"SearXNG could not be reached ({type(error).__name__}).") from None
    if response.status_code != 200:
        problem = _status_problem(response, "SearXNG")
        if response.status_code == 403:
            problem += " Enable the json format under search.formats in settings.yml."
        raise SearchError(problem)
    try:
        body = response.json()
    except ValueError:
        raise SearchError("SearXNG sent an answer that is not JSON (is format=json on?).") from None
    items = body.get("results") if isinstance(body, dict) else None
    return _normalise(items, sites, date="publishedDate")


def search(query: str, sites=None, timeout: float | None = None) -> list[Result]:
    """Search the web. `sites` limits results to these domains (and their subdomains)."""
    name = provider()
    if name is None:
        raise SearchError("Web search is not configured.")
    query = " ".join(str(query or "").split())[:300]
    if not query:
        raise SearchError("The query is empty.")
    timeout = timeout or get_settings().research_timeout_seconds
    domains = clean_sites(sites)
    if name == "tavily":
        return _tavily(query, domains, timeout)
    return _searxng(query, domains, timeout)


def tavily_extract(url: str, timeout: float | None = None) -> tuple[str, str]:
    """Page text through Tavily's extract endpoint: (final url, text). Raises SearchError."""
    timeout = timeout or get_settings().research_timeout_seconds
    payload = {
        "urls": [url],
        "extract_depth": "basic",
        "format": "text",
        "timeout": max(1.0, min(float(timeout), 60.0)),
    }
    headers = {"Authorization": f"Bearer {get_settings().tavily_api_key}"}
    try:
        with _client(timeout + 5) as http:
            response = http.post(TAVILY_EXTRACT, json=payload, headers=headers)
    except httpx.HTTPError as error:
        raise SearchError(f"Tavily could not be reached ({type(error).__name__}).") from None
    if response.status_code != 200:
        raise SearchError(_status_problem(response, "Tavily"))
    try:
        body = response.json()
    except ValueError:
        raise SearchError("Tavily sent an answer that is not JSON.") from None
    for item in body.get("results") or [] if isinstance(body, dict) else []:
        text = str(item.get("raw_content") or "").strip() if isinstance(item, dict) else ""
        if text:
            return str(item.get("url") or url), text
    raise SearchError("Tavily could not extract this page.")
