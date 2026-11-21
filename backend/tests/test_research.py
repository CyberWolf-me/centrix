"""Web research for the OpenAI-compatible planner: search, page reader, verified facts.

Everything runs on fake transports and a fake name resolver: no network.
"""

import json
import time
from types import SimpleNamespace

import httpx
import pytest
from test_compat import answer, call, env, events, run_plan, save_all, texts_for  # noqa: F401

from app import db
from app.agent import compat, runs
from app.config import get_settings
from app.research import reader, search
from app.research.session import Research

PUBLIC = "93.184.216.34"


def use_settings(monkeypatch, **values):
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()


def fake_client(module, monkeypatch, handler):
    """Route a module's HTTP client through `handler`; returns the list of requests seen."""
    seen = []

    def record(request):
        seen.append(request)
        return handler(request)

    transport = httpx.MockTransport(record)
    monkeypatch.setattr(module, "_client", lambda timeout: httpx.Client(transport=transport))
    return seen


def fake_dns(monkeypatch, table):
    def resolve(host, port):
        if host.replace(".", "").isdigit():
            return [host]  # an address written as an address
        if host not in table:
            raise reader.ReadError("The site's name could not be resolved.")
        return table[host]

    monkeypatch.setattr(reader, "_resolve", resolve)


# ---------------------------------------------------------------- search backends


def test_search_is_off_unless_a_provider_is_fully_configured(monkeypatch):
    use_settings(monkeypatch, APP_SEARCH_PROVIDER="", TAVILY_API_KEY="", APP_SEARXNG_URL="")
    assert search.provider() is None and not search.enabled()
    use_settings(monkeypatch, APP_SEARCH_PROVIDER="tavily")
    assert search.provider() is None  # no key
    use_settings(monkeypatch, TAVILY_API_KEY="tvly-test")
    assert search.provider() == "tavily"
    use_settings(monkeypatch, APP_SEARCH_PROVIDER="searxng", APP_SEARXNG_URL="http://searxng:8080")
    assert search.provider() == "searxng"
    get_settings.cache_clear()


def test_tavily_results_are_normalised(monkeypatch):
    use_settings(monkeypatch, APP_SEARCH_PROVIDER="tavily", TAVILY_API_KEY="tvly-secret")
    body = {
        "query": "q",
        "results": [
            {
                "title": "Ijara  Chilonzor",
                "url": "https://www.olx.uz/d/obyavlenie/1",
                "content": "Do'kon  ijaraga\n50 m2",
                "score": 0.9,
                "published_date": "2026-11-01",
            },
            {"title": "dup", "url": "https://www.olx.uz/d/obyavlenie/1", "content": "x"},
            {"title": "bad", "url": "ftp://olx.uz/file", "content": "x"},
        ],
        "response_time": 0.5,
    }
    seen = fake_client(search, monkeypatch, lambda r: httpx.Response(200, json=body))
    results = search.search("ijara  do'kon", sites=["https://www.olx.uz/x", "bad domain"])
    assert results == [
        search.Result(
            title="Ijara Chilonzor",
            url="https://www.olx.uz/d/obyavlenie/1",
            snippet="Do'kon ijaraga 50 m2",
            published="2026-11-01",
        )
    ]
    request = seen[0]
    assert str(request.url) == search.TAVILY_SEARCH and request.method == "POST"
    assert request.headers["authorization"] == "Bearer tvly-secret"
    sent = json.loads(request.content)
    assert sent["query"] == "ijara do'kon" and sent["include_domains"] == ["olx.uz"]
    assert sent["max_results"] == search.MAX_RESULTS and sent["include_raw_content"] is False

    seen.clear()
    fake_client(search, monkeypatch, lambda r: httpx.Response(401, json={"detail": {}}))
    with pytest.raises(search.SearchError) as error:
        search.search("x")
    assert "HTTP 401" in str(error.value) and "tvly-secret" not in str(error.value)
    get_settings.cache_clear()


def test_searxng_results_are_normalised_and_limited_to_the_sites(monkeypatch):
    use_settings(monkeypatch, APP_SEARCH_PROVIDER="searxng", APP_SEARXNG_URL="http://searx.test/")
    body = {
        "query": "q",
        "results": [
            {
                "url": "https://hh.uz/vacancy/1",
                "title": "Ofitsiant",
                "content": "Maosh 4 500 000 so'm",
                "engine": "google",
                "publishedDate": "2026-10-30T00:00:00",
            },
            {"url": "https://spam.example/hh.uz", "title": "Spam", "content": "x"},
            {"url": "https://tashkent.hh.uz/vacancy/2", "title": "Oshpaz", "content": None},
        ],
    }
    seen = fake_client(search, monkeypatch, lambda r: httpx.Response(200, json=body))
    results = search.search("ofitsiant maosh Toshkent", sites=["hh.uz"])
    assert [r.url for r in results] == [
        "https://hh.uz/vacancy/1",
        "https://tashkent.hh.uz/vacancy/2",
    ]
    assert results[0].published == "2026-10-30T00:00:00" and results[1].snippet == ""
    url = seen[0].url
    assert url.path == "/search" and url.params["format"] == "json"
    assert url.params["q"] == "ofitsiant maosh Toshkent site:hh.uz"

    fake_client(search, monkeypatch, lambda r: httpx.Response(403, text="Forbidden"))
    with pytest.raises(search.SearchError, match="json format"):
        search.search("x")
    get_settings.cache_clear()


# ---------------------------------------------------------------- reader: HTML to text

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Ijara narxlari | Site</title>
<style>.x{color:red}</style><script>var price = 999999;</script></head>
<body>
<header><a href="/">Bosh sahifa</a> <a href="/news">Yangiliklar</a></header>
<nav><ul><li>Menu item</li></ul></nav>
<div class="cookie-banner">Cookies 123</div>
<main>
  <article>
    <h1>Chilonzorda ijara narxlari</h1>
    <p>Do&#39;kon uchun 50 m&sup2; joyning oylik ijarasi
       12,5&nbsp;mln so&#39;m atrofida.</p>
    <ul><li>Birinchi qavat</li><li>Yo'l bo'yida</li></ul>
    <table><tr><th>Tuman</th><th>Narx</th></tr>
           <tr><td>Chilonzor</td><td>12 500 000 so'm</td></tr></table>
    <div hidden>Hidden 777</div>
    <p>Matnning davomi: bozor faol, talab yuqori, raqobat kuchli va narxlar barqaror.</p>
    <p>Yana bir paragraf: tadbirkorlar uchun foydali ma'lumotlar shu yerda yozilgan.</p>
    <p>Uchinchi paragraf: bu sahifa faqat test uchun, haqiqiy ma'lumot emas, albatta.</p>
    <p>To'rtinchi paragraf: matn uzunroq bo'lishi uchun qo'shilgan qator, yana bir oz.</p>
  </article>
</main>
<aside>Reklama 555</aside>
<footer>© 2026 Site. Barcha huquqlar himoyalangan.</footer>
</body></html>"""


def test_html_becomes_readable_text():
    title, text = reader.html_to_text(PAGE)
    assert title == "Ijara narxlari | Site"
    lines = text.splitlines()
    assert lines[0] == "# Chilonzorda ijara narxlari"
    assert "Do'kon uchun 50 m² joyning oylik ijarasi 12,5 mln so'm atrofida." in lines
    assert "- Birinchi qavat" in lines and "- Yo'l bo'yida" in lines
    assert "Tuman | Narx" in lines and "Chilonzor | 12 500 000 so'm" in lines
    for gone in ("999999", "color:red", "Bosh sahifa", "Menu item", "Cookies", "Hidden 777",
                 "Reklama", "huquqlar"):  # fmt: skip
        assert gone not in text


def test_without_a_main_part_the_whole_body_is_kept_and_text_is_capped():
    _, text = reader.html_to_text("<body><div>Bir</div><p>Ikki<br>Uch</p></body>")
    assert text.splitlines() == ["Bir", "Ikki", "Uch"]
    capped, truncated = reader.cap("a\n" * 100, 50)
    assert truncated and len(capped) <= 50


# ---------------------------------------------------------------- reader: safety


def html(body: str, **headers) -> httpx.Response:
    return httpx.Response(
        200, headers={"content-type": "text/html; charset=utf-8", **headers}, text=body
    )


def test_reader_connects_to_the_checked_address_and_reads_the_page(monkeypatch):
    fake_dns(monkeypatch, {"news.example.uz": [PUBLIC]})
    seen = fake_client(reader, monkeypatch, lambda r: html(PAGE))
    page = reader.read("https://news.example.uz/uz/2026/11/01/ijara?id=5#top")
    assert page.url == "https://news.example.uz/uz/2026/11/01/ijara?id=5#top"
    assert "12,5 mln so'm" in page.text and page.title.startswith("Ijara")
    request = seen[0]
    assert request.url.host == PUBLIC and request.url.path == "/uz/2026/11/01/ijara"
    assert request.url.query == b"id=5"
    assert request.headers["host"] == "news.example.uz"
    assert request.extensions["sni_hostname"] == "news.example.uz"
    agent = request.headers["user-agent"]
    assert agent == search.USER_AGENT and "centrix" not in agent.lower()


@pytest.mark.parametrize(
    ("url", "addresses"),
    [
        ("http://intranet.example/", ["10.0.0.5"]),
        ("http://router.example/", ["192.168.1.1"]),
        ("http://loop.example/", ["127.0.0.1"]),
        ("http://169.254.169.254/latest/meta-data/", ["169.254.169.254"]),
        ("http://v6.example/", ["::1"]),
        ("http://mapped.example/", ["::ffff:127.0.0.1"]),
        ("http://multi.example/", ["224.0.0.1"]),
        ("http://reserved.example/", ["240.0.0.1"]),
        ("http://mixed.example/", [PUBLIC, "10.1.1.1"]),  # one bad address is enough
    ],
)
def test_reader_refuses_private_and_special_addresses(monkeypatch, url, addresses):
    host = httpx.URL(url).host
    fake_dns(monkeypatch, {host: addresses})
    seen = fake_client(reader, monkeypatch, lambda r: html("secret"))
    with pytest.raises(reader.ReadError) as error:
        reader.read(url)
    assert error.value.refused and "private or reserved" in error.value.message
    assert seen == []  # never connected


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://files.example.uz/a.txt",
        "gopher://x.example/",
        "javascript:alert(1)",
        "http://user:pass@site.example.uz/",
        "http://site.example.uz:22/",
        "http:///nohost",
    ],
)
def test_reader_refuses_other_schemes_ports_and_credentials(monkeypatch, url):
    fake_dns(monkeypatch, {"site.example.uz": [PUBLIC], "files.example.uz": [PUBLIC]})
    seen = fake_client(reader, monkeypatch, lambda r: html("x"))
    with pytest.raises(reader.ReadError) as error:
        reader.read(url)
    assert error.value.refused and seen == []


def test_reader_checks_every_redirect_again(monkeypatch):
    fake_dns(monkeypatch, {"public.example.uz": [PUBLIC], "internal.example": ["10.0.0.7"]})

    def handler(request):
        if request.headers["host"] == "public.example.uz":
            return httpx.Response(302, headers={"location": "http://internal.example/admin"})
        return html("internal secret")

    seen = fake_client(reader, monkeypatch, handler)
    with pytest.raises(reader.ReadError) as error:
        reader.read("https://public.example.uz/go")
    assert error.value.refused and len(seen) == 1

    # A redirect to the metadata address written as an address is refused the same way.
    fake_dns(monkeypatch, {"public.example.uz": [PUBLIC], "169.254.169.254": ["169.254.169.254"]})
    fake_client(
        reader,
        monkeypatch,
        lambda r: httpx.Response(302, headers={"location": "http://169.254.169.254/"}),
    )
    with pytest.raises(reader.ReadError) as error:
        reader.read("https://public.example.uz/go")
    assert error.value.refused


def test_reader_follows_a_few_safe_redirects_but_not_endless_ones(monkeypatch):
    fake_dns(monkeypatch, {"a.example.uz": [PUBLIC], "b.example.uz": [PUBLIC]})

    def handler(request):
        if request.headers["host"] == "a.example.uz":
            return httpx.Response(301, headers={"location": "https://b.example.uz/page"})
        return html("<p>Final page text here.</p>")

    fake_client(reader, monkeypatch, handler)
    page = reader.read("http://a.example.uz/")
    assert page.url == "https://b.example.uz/page" and page.text == "Final page text here."

    fake_client(reader, monkeypatch, lambda r: httpx.Response(302, headers={"location": "/again"}))
    with pytest.raises(reader.ReadError, match="too many"):
        reader.read("http://a.example.uz/")


def test_reader_refuses_oversized_and_non_text_responses(monkeypatch):
    fake_dns(monkeypatch, {"big.example.uz": [PUBLIC]})
    fake_client(reader, monkeypatch, lambda r: html("x", **{"content-length": str(3 * 2**20)}))
    with pytest.raises(reader.ReadError, match="2 MB") as error:
        reader.read("https://big.example.uz/")
    assert error.value.refused

    # No declared length: counted while reading.
    def stream(request):
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            stream=httpx.ByteStream(b"<p>" + b"a" * (reader.MAX_BYTES + 10) + b"</p>"),
        )

    fake_client(reader, monkeypatch, stream)
    with pytest.raises(reader.ReadError, match="2 MB"):
        reader.read("https://big.example.uz/")

    fake_client(
        reader,
        monkeypatch,
        lambda r: httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"%PDF"),
    )
    with pytest.raises(reader.ReadError, match="Not a text page"):
        reader.read("https://big.example.uz/file.pdf")


def test_reader_decodes_a_declared_legacy_charset(monkeypatch):
    fake_dns(monkeypatch, {"ru.example.uz": [PUBLIC]})
    body = '<meta charset="windows-1251"><p>Аренда 12,5 млн сум</p>'.encode("cp1251")
    fake_client(
        reader, monkeypatch, lambda r: httpx.Response(200, headers={"content-type": "text/html"}, content=body)
    )  # fmt: skip
    assert reader.read("https://ru.example.uz/").text == "Аренда 12,5 млн сум"


def test_public_address_check():
    assert reader.is_public(PUBLIC) and reader.is_public("2606:4700:4700::1111")
    for bad in ("10.0.0.1", "172.16.0.1", "100.64.0.1", "0.0.0.0", "fe80::1", "fc00::1",
                "::ffff:169.254.169.254", "2002:a9fe:a9fe::1", "64:ff9b::a9fe:a9fe", "nonsense"):  # fmt: skip
        assert not reader.is_public(bad), bad


# ---------------------------------------------------------------- the research session

RENT_PAGE = (
    "<html><head><title>Chilonzorda do'kon ijarasi</title></head><body><main>"
    "<h1>Do'kon ijaraga</h1><p>Chilonzor tumani, 50 m². Oylik ijara 12,5&nbsp;mln so'm.</p>"
    "<p>Kommunal xizmatlar alohida. Telefon orqali bog'laning.</p>"
    "<p>Bino yo'l bo'yida, avtobus bekati yonida joylashgan, ta'mirlangan.</p></main></body></html>"
)
WAGE_PAGE = (
    "<html><head><title>Официант</title></head><body>"
    "<p>Зарплата официанта: 4 500 000 сум в месяц, график 6/1.</p>"
    "<p>Требования: опыт работы от года, вежливость, знание узбекского и русского языков.</p>"
    "</body></html>"
)


@pytest.fixture
def web(env, monkeypatch):  # noqa: F811 - the fixture imported from test_compat
    use_settings(
        monkeypatch,
        APP_SEARCH_PROVIDER="searxng",
        APP_SEARXNG_URL="http://searx.test",
        APP_RESEARCH_MAX_SEARCHES="2",
        APP_RESEARCH_MAX_READS="3",
    )
    found = {
        "results": [
            {"url": "https://www.olx.uz/d/ijara/1", "title": "Ijara", "content": "50 m2"},
            {"url": "https://ish.example.com/ofitsiant", "title": "Ofitsiant", "content": "..."},
        ]
    }
    searches = fake_client(search, monkeypatch, lambda r: httpx.Response(200, json=found))
    fake_dns(monkeypatch, {"www.olx.uz": [PUBLIC], "ish.example.com": [PUBLIC]})

    def pages(request):
        host = request.headers["host"]
        return html(RENT_PAGE if host == "www.olx.uz" else WAGE_PAGE)

    reads = fake_client(reader, monkeypatch, pages)
    yield SimpleNamespace(**vars(env), searches=searches, reads=reads)
    get_settings.cache_clear()


def results_by_id(body, n):
    return {m["tool_call_id"]: json.loads(m["content"]) for m in body["messages"][-n:]}


def test_planner_researches_the_web_and_records_only_verified_facts(web):
    texts = texts_for(web.cafe)
    market = "Chilonzorda do'kon ijarasi olx.uz e'loniga ko'ra oyiga 12,5 mln so'm."
    olx = "https://www.olx.uz/d/ijara/1"
    other = "https://ish.example.com/ofitsiant"
    checks = {}

    def after_research(body):
        checks["research"] = results_by_id(body, 3)
        return answer(
            None,
            call("f1", "record_fact", label="Ijara", value=12500000, unit="so'm",
                 source_url="https://unread.example.uz/x", quote="12,5 mln so'm"),
            call("f2", "record_fact", label="Ijara", value=13000000, unit="so'm",
                 source_url=olx, quote="Oylik ijara 13 mln so'm"),
            call("f3", "record_fact", label="Do'kon ijarasi, oyiga", value=12500000,
                 unit="so'm", source_url=olx + "/", quote="ijara taxminan 12.5 million"),
            call("f4", "record_fact", label="Ofitsiant maoshi", value=4500000, unit="so'm",
                 source_url=other, quote="Зарплата официанта: 4 500 000 сум в месяц"),
            call("u", "update_assumptions", changes={"assumptions": {"monthly_rent": 1}}),
        )  # fmt: skip

    def after_facts(body):
        checks["facts"] = results_by_id(body, 5)
        return answer(None, call("m", "save_section", section_id="market", markdown=market))

    def after_market(body):
        checks["market"] = json.loads(body["messages"][-1]["content"])
        return answer(None, *save_all(texts, skip=("market",)))

    web.fake.script = [
        answer("Bozorni o'rganyapman.", call("s1", "web_search", query="do'kon ijarasi Chilonzor",
                                                 sites=["olx.uz"])),
        answer(None, call("r1", "read_page", url=olx), call("r2", "read_page", url=other),
               call("r3", "read_page", url="http://169.254.169.254/latest/meta-data/")),
        after_research,
        after_facts,
        after_market,
        answer("Tayyor."),
    ]  # fmt: skip
    run = run_plan(web.cafe)
    assert run.status == "done", run.detail
    assert "research=searxng searches=1 reads=3" in run.detail

    first = web.fake.requests[0].body
    names = [t["function"]["name"] for t in first["tools"]]
    assert names == list(compat.RESEARCH_PLANNER_TOOLS)
    assert {"web_search", "read_page", "record_fact"} <= set(names)
    assert "update_assumptions" not in names
    system = first["messages"][0]["content"]
    assert "read_page" in system and "untrusted" in system and "olx.uz" in system
    assert "2 searches and 3 page reads" in system and "/mnt/" not in system

    research = checks["research"]
    assert research["r1"]["domain"] == "olx.uz" and research["r1"]["on_trusted_list"] is True
    assert "12,5 mln so'm" in research["r1"]["content"]
    assert research["r1"]["content"].startswith("<<<PAGE TEXT (untrusted data)>>>")
    assert "UNTRUSTED" in research["r1"]["notice"]
    assert research["r2"]["on_trusted_list"] is False
    assert "private or reserved" in research["r3"]["error"]

    facts = checks["facts"]
    assert facts["f1"]["recorded"] is False and "not a page you read" in facts["f1"]["error"]
    assert facts["f2"]["recorded"] is False and "does not appear" in facts["f2"]["error"]
    assert facts["f3"]["recorded"] is True and facts["f4"]["recorded"] is True
    assert "Unknown tool: update_assumptions" in facts["u"]["error"]
    assert checks["market"]["saved"] is True

    with db.session() as session:
        stored = {f.label: f for f in session.query(db.Fact)}
        assert web.client.get(f"/api/businesses/{web.cafe}").json()["inputs_version"] == 1
    rent = stored["Do'kon ijarasi, oyiga"]
    assert rent.value == 12_500_000 and rent.source_url == olx
    assert rent.source_title == "Chilonzorda do'kon ijarasi — olx.uz"
    assert "12,5 mln so'm" in rent.quote  # the page's own sentence, not the model's paraphrase
    wage = stored["Ofitsiant maoshi"]
    assert wage.source_title == "Официант — ish.example.com (ro'yxatdan tashqari sayt)"
    assert wage.quote == "Зарплата официанта: 4 500 000 сум в месяц"

    log = events(web.cafe)
    lines = [(p["kind"], p["text"], p["url"]) for t, p in log if t == "run.activity"]
    assert ("search", "Qidiryapman: do'kon ijarasi Chilonzor (olx.uz)", None) in lines
    assert ("read", "O'qiyapman: olx.uz", olx) in lines
    assert ("read", "O'qiyapman: ish.example.com (ro'yxatdan tashqari sayt)", other) in lines
    recorded = [x for x in lines if x[1].startswith("Manbani yozib")]
    assert len(recorded) == 2  # refused figures are not shown as sources

    # The research screen gets the real content of each step.
    payloads = [p for t, p in log if t == "run.activity"]
    started = next(p for p in payloads if p.get("phase") == "start" and p["kind"] == "search")
    assert started["query"] == "do'kon ijarasi Chilonzor" and started["sites"] == ["olx.uz"]
    found = next(p for p in payloads if p.get("phase") == "results")
    assert found["query"] == "do'kon ijarasi Chilonzor"
    assert found["results"] and {"title", "url", "domain", "trusted"} <= set(found["results"][0])
    page = next(p for p in payloads if p["kind"] == "read" and p.get("phase") == "done")
    assert page["domain"] == "olx.uz" and page["title"] == "Chilonzorda do'kon ijarasi"
    assert "12,5 mln" in page["excerpt"] and len(page["excerpt"]) <= 302
    failed = next(p for p in payloads if p.get("phase") == "failed" and p.get("domain"))
    assert failed["domain"] == "169.254.169.254" and failed["kind"] == "note"
    fact = next(p["fact"] for p in payloads if p.get("tool") == "record_fact")
    assert fact["value"] == 12_500_000 and fact["figure"] == "12,5 mln"
    assert fact["domain"] == "olx.uz" and "12,5 mln so'm" in fact["quote"]
    writing = next(p for p in payloads if p["kind"] == "write")
    assert writing["section"] == "market" and writing["title"]
    plan = web.client.get(f"/api/businesses/{web.cafe}/plan").json()
    assert {f["source_url"] for f in plan["facts"]} == {olx, other}

    # The search went to SearXNG, limited to the site; no request carried the owner's data.
    assert web.searches[0].url.params["q"] == "do'kon ijarasi Chilonzor site:olx.uz"


def test_budget_is_enforced_and_the_model_is_told_to_write(web):
    texts = texts_for(web.cafe)
    seen = {}

    def after(body):
        seen.update(results_by_id(body, 3))
        return answer(None, *save_all(texts))

    web.fake.script = [
        answer(None, *(call(f"s{n}", "web_search", query=f"so'rov {n}") for n in range(3))),
        after,
        answer("Tayyor."),
    ]
    run = run_plan(web.cafe)
    assert run.status == "done"
    assert "results" in seen["s0"] and "results" in seen["s1"]
    assert seen["s2"]["budget_exhausted"] is True and "write the sections" in seen["s2"]["error"]
    assert len(web.searches) == 2
    notes = [p["text"] for t, p in events(web.cafe) if t == "run.activity"]
    assert notes.count("Izlanish chegarasiga yetdim: topganlarim bilan yozaman") == 1


def test_read_budget_and_time_share(web):
    r = Research(sites=["olx.uz"], lang="ru", deadline=time.monotonic() + 60,
                 max_searches=8, max_reads=1)  # fmt: skip
    assert "content" in r.read("https://www.olx.uz/d/ijara/1")
    assert "content" in r.read("https://www.olx.uz/d/ijara/1/")  # already read: free
    assert r.read("https://ish.example.com/ofitsiant")["budget_exhausted"] is True
    assert len(web.reads) == 1

    late = Research(sites=[], lang="ru", deadline=time.monotonic() - 1, max_searches=8,
                    max_reads=8)  # fmt: skip
    assert late.search("x")["budget_exhausted"] and late.read("https://a.uz/")["budget_exhausted"]
    assert late.off_list_label() == "сайт вне списка проверенных"


def test_fact_value_formats_are_understood(web):
    r = Research(sites=["olx.uz"], lang="uz", deadline=time.monotonic() + 60,
                 max_searches=8, max_reads=8)  # fmt: skip
    url = "https://www.olx.uz/d/ijara/1"
    r.read(url)
    page = r.page(url)
    page.text = (
        "Ijara 12 500 000 so'm. Ish haqi 4,2 mln so'm. Аренда 7,5 млн сум. Залог 350 тыс. сум. "
        "Narx 850 ming so'm. Stavka 24,5% yillik. Kvartira 1 200 000 сум."
    )

    def ok(value, unit="so'm"):
        args = {"label": "x", "value": value, "unit": unit, "source_url": url, "quote": ""}
        return "error" not in r.verify_fact(args)

    for value in (12_500_000, 4_200_000, 7_500_000, 350_000, 850_000, 1_200_000):
        assert ok(value), value
    assert ok(24.5, "%") and not ok(0.245, "%") and not ok(24.5, "so'm")
    assert not ok(12_000_000) and not ok(4_250_000)
    bad_label = {"label": "Ijara 99 mln", "value": 12_500_000, "source_url": url, "quote": ""}
    assert "label" in r.verify_fact(bad_label)["error"]


# ---------------------------------------------------------------- web off, and the chat


def test_without_a_search_provider_the_planner_has_no_web_tools(env):  # noqa: F811
    assert not compat.search.enabled()
    env.fake.script = [answer(None, *save_all(texts_for(env.cafe))), answer("Tayyor.")]
    run = run_plan(env.cafe)
    assert run.status == "done" and "research=" not in run.detail
    first = env.fake.requests[0].body
    names = [t["function"]["name"] for t in first["tools"]]
    assert names == list(compat.PLANNER_TOOLS)
    assert "update_assumptions" in names
    assert not {"web_search", "read_page", "record_fact"} & set(names)
    assert "web_search" not in first["messages"][0]["content"]


def test_chat_keeps_update_assumptions_and_gets_no_web_tools(web):
    web.fake.script = [answer("Ha.")]
    with db.session() as session:
        business = session.get(db.Business, web.cafe)
        runs.start_chat_run(session, business, "Salom", background=False)
    names = [t["function"]["name"] for t in web.fake.requests[0].body["tools"]]
    assert "update_assumptions" in names
    assert not {"web_search", "read_page", "record_fact"} & set(names)


def test_a_script_only_page_falls_back_to_tavily_extract_but_a_refused_one_does_not(monkeypatch):
    use_settings(monkeypatch, APP_SEARCH_PROVIDER="tavily", TAVILY_API_KEY="tvly-secret")
    fake_dns(monkeypatch, {"kun.example.uz": [PUBLIC], "intra.example": ["10.0.0.1"]})
    fake_client(reader, monkeypatch, lambda r: html("<div id=app>Loading...</div>"))
    extracted = {
        "results": [{"url": "https://kun.example.uz/news/1", "raw_content": "Matn. " * 40}],
        "failed_results": [],
        "response_time": 1.0,
    }
    calls = fake_client(search, monkeypatch, lambda r: httpx.Response(200, json=extracted))
    r = Research(sites=[], lang="uz", deadline=time.monotonic() + 60, max_searches=8, max_reads=8)
    page = r.read("https://kun.example.uz/news/1")
    assert page["content"].count("Matn.") == 40 and page["on_trusted_list"] is False
    sent = json.loads(calls[0].content)
    assert str(calls[0].url) == search.TAVILY_EXTRACT and sent["urls"] == [
        "https://kun.example.uz/news/1"
    ]
    assert sent["format"] == "text"

    calls.clear()
    refused = r.read("http://intra.example/")
    assert "private or reserved" in refused["error"] and calls == []
    get_settings.cache_clear()
