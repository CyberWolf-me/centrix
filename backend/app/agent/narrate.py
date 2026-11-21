"""What the research screen is told about each step, with the real content of the step.

Every runner reports its work through `RunLog.activity`: one line of text for the log, and
since Centrix v2 a structured payload so the screen can show the actual thing: the query and
the results of a search, the address, title and a passage of a page read, the figure taken
from it, the calculator used and its headline figure, the section being written.

Nothing here computes a figure: every value is copied from a tool's result.
"""

from __future__ import annotations

import re

from app.agent.runs import RunLog
from app.lang import pick
from app.research.session import host_of

EXCERPT_CHARS = 300
MAX_RESULTS = 8

_LINES = {
    "results": (
        "{n} ta natija topildi: {sites}",
        "Нашёл результатов: {n} — {sites}",
        "{n} results: {sites}",
    ),
    "no_results": (
        "Bu so'rov bo'yicha hech narsa topilmadi",
        "По этому запросу ничего не нашлось",
        "Nothing came up for this search",
    ),
    "search_failed": (
        "Qidiruv javob bermadi, boshqacha izlab ko'raman",
        "Поиск не ответил, попробую иначе",
        "The search didn't answer; I'll try another way",
    ),
    "read_done": ("O'qidim: {title}", "Прочитал: {title}", "Read: {title}"),
    "read_failed": (
        "{site} sahifasi ochilmadi, boshqasini olaman",
        "Страница {site} не открылась, беру другую",
        "{site} wouldn't open; taking another page",
    ),
    "stat_read": (
        "stat.uz: {label} — {place}, {period}",
        "stat.uz: {label} — {place}, {period}",
        "stat.uz: {label} — {place}, {period}",
    ),
    "writing": (
        "«{title}» bo'limini yozyapman",
        "Пишу раздел «{title}»",
        "Writing “{title}”",
    ),
    "get_plan": (
        "Hisob-kitob natijalarini o'qiyapman",
        "Читаю результаты расчётов",
        "Reading the results of the calculations",
    ),
    "get_benchmarks": (
        "Shu turdagi bizneslar uchun odatiy ko'rsatkichlarni ko'ryapman",
        "Смотрю типичные показатели для такого бизнеса",
        "Looking at typical figures for this kind of business",
    ),
    "compare_tax_regimes": (
        "Soliq rejimlarini solishtiryapman",
        "Сравниваю налоговые режимы",
        "Comparing the tax regimes",
    ),
    "what_if_loan": (
        "Kredit to'lovini hisoblayapman",
        "Считаю платёж по кредиту",
        "Working out the loan payment",
    ),
    "update_assumptions": ("Qayta hisoblayapman", "Пересчитываю", "Recalculating"),
    "set_figure_from_fact": (
        "Topilgan raqamni hisob-kitobga qo'yyapman",
        "Ставлю найденную цифру в расчёт",
        "Putting the figure I found into the numbers",
    ),
    "market_snapshot": (
        "Statistika agentligi ma'lumotlarini ochyapman",
        "Открываю данные Агентства статистики",
        "Opening the Statistics Agency's figures",
    ),
}


_PHONE = re.compile(r"(?<![\w])\+?\(?\d{2,3}\)?(?:[\s\-.]?\(?\d{2,3}\)?){2,4}[\s\-.]?\d{2}(?![\w])")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def redact(text: str) -> str:
    """Phone numbers and e-mail addresses found on pages are not shown or kept."""
    text = _EMAIL.sub("…@…", text)
    return _PHONE.sub(lambda m: m.group(0) if _money_like(m.group(0)) else "•• ••• •• ••", text)


def _money_like(text: str) -> bool:
    # "12 500 000" or "1 250 000" are figures, not phones: phones start with + or 0/9 and are long.
    digits = re.sub(r"\D", "", text)
    return not (text.startswith("+") or (len(digits) >= 9 and digits[0] in "89" and " " in text))


def snippet_text(text: str, title: str = "") -> str:
    """A result's snippet without the "Title: ..." echo and markdown marks some search APIs add."""
    text = re.sub(r"[#*_`>|]+", " ", str(text or ""))
    text = re.sub(r"^\s*Title:\s*", "", text)
    title = " ".join(re.sub(r"[#*_`>|]+", " ", str(title or "")).split())
    flat = " ".join(text.split())
    if title and flat.startswith(title):
        flat = flat[len(title) :].lstrip(" -:|")
    return flat


def line(lang: str, key: str, **params) -> str:
    return pick(lang, *_LINES[key]).format(**params)


_CYRILLIC = re.compile(r"[\u0400-\u04FF]")
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)


def in_language(text: str, lang: str) -> bool:
    """Whether `text` is written in the script of `lang`: Cyrillic for Russian, Latin for
    Uzbek and English. A site's name or a short quote in the other script passes (the test
    is the share of letters); a sentence the model wrote in the wrong language does not."""
    letters = _LETTER.findall(str(text or ""))
    if len(letters) < 8:
        return True
    share = len(_CYRILLIC.findall(text)) / len(letters)
    return share >= 0.5 if lang == "ru" else share <= 0.35


def _clean(text: str, limit: int) -> str:
    text = redact(" ".join(str(text or "").split()))
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# ---------------------------------------------------------------- web


def search_started(log: RunLog, text: str, query: str, sites: list[str]) -> None:
    log.activity("search", text, phase="start", query=_clean(query, 200), sites=sites[:10])


def search_done(log: RunLog, lang: str, query: str, result: dict) -> None:
    """The results the search engine gave back, as the model saw them (titles and addresses)."""
    if "error" in result:
        if not result.get("budget_exhausted"):
            log.activity("note", line(lang, "search_failed"), phase="failed", query=query)
        return
    results = [
        {
            "title": _clean(r.get("title") or r.get("domain") or "", 140),
            "url": r.get("url"),
            "domain": r.get("domain") or host_of(r.get("url") or ""),
            "trusted": bool(r.get("on_trusted_list")),
            "snippet": _clean(snippet_text(r.get("snippet") or "", r.get("title") or ""), 180),
        }
        for r in result.get("results", [])[:MAX_RESULTS]
        if r.get("url")
    ]
    if not results:
        log.activity("search", line(lang, "no_results"), phase="results", query=query, results=[])
        return
    domains = list(dict.fromkeys(r["domain"] for r in results))
    text = line(lang, "results", n=len(results), sites=", ".join(domains[:4]))
    log.activity("search", text, phase="results", query=query, results=results)


def read_started(log: RunLog, text: str, url: str) -> None:
    log.activity("read", text, url or None, phase="start", domain=host_of(url) or None)


_WORD = re.compile(r"[\w'‘’ʻ]{4,}", re.UNICODE)
_DIGIT = re.compile(r"\d")


def passage(text: str, hints: list[str], limit: int = EXCERPT_CHARS) -> str:
    """The passage of a page most worth showing: figures and the words of the search.

    Windows of about `limit` characters are scored by digits and by words of the query; the
    best one is returned, cut at word boundaries. Only text of the page, never rewritten.
    """
    flat = " ".join(str(text or "").split())
    if len(flat) <= limit:
        return flat
    words = {w.lower() for hint in hints for w in _WORD.findall(hint)}
    best, best_score = 0, -1.0
    step = max(40, limit // 4)
    for start in range(0, max(1, len(flat) - limit // 2), step):
        window = flat[start : start + limit].lower()
        score = min(len(_DIGIT.findall(window)), 30) * 1.0
        score += sum(3.0 for w in words if w in window)
        score -= window.count(" - ") * 1.5 + window.count(" | ") * 1.5  # menus and breadcrumbs
        if start == 0:
            score -= 4  # page tops are menus and headers more often than not
        if score > best_score:
            best, best_score = start, score
    start = best
    if start:
        space = flat.find(" ", start)
        start = space + 1 if 0 <= space < start + 30 else start
    chunk = flat[start : start + limit]
    if start + limit < len(flat) and " " in chunk[limit // 2 :]:
        chunk = chunk[: chunk.rfind(" ")]
    out = ("…" if start else "") + chunk.strip() + ("…" if start + len(chunk) < len(flat) else "")
    return redact(out)


def read_done(log: RunLog, lang: str, url: str, result: dict, page, hints: list[str]) -> None:
    """The page as it was read: final address, title and a passage of its text."""
    domain = host_of(url) or url
    if "error" in result or page is None:
        if not result.get("budget_exhausted"):
            log.activity(
                "note",
                line(lang, "read_failed", site=domain),
                url or None,
                phase="failed",
                domain=domain,
            )
        return
    title = _clean(page.title or result.get("title") or page.domain, 160)
    log.activity(
        "read",
        line(lang, "read_done", title=_clean(title, 90)),
        page.url,
        phase="done",
        domain=page.domain,
        title=title,
        excerpt=passage(page.text, hints),
        trusted=bool(page.trusted),
    )


def _figure_text(quote: str, value: float, percent: bool) -> str | None:
    """How the figure is written in the quote ("12,5 mln", "260 300"), for highlighting."""
    from app.research.session import _matches

    hits = _matches(quote, value, percent)
    if not hits:
        return None
    n = hits[0]
    return quote[n.start : n.end]


def fact_recorded(log: RunLog, text: str, fact) -> None:
    """A figure taken from a page, with the sentence it stands in."""
    quote = _clean(fact.quote or "", 400)
    percent = (fact.unit or "") == "%"
    log.activity(
        "calc",
        text,
        fact.source_url,
        tool="record_fact",
        fact={
            "label": fact.label,
            "value": fact.value,
            "unit": fact.unit,
            "quote": quote,
            "figure": _figure_text(quote, fact.value, percent),
            "url": fact.source_url,
            "domain": host_of(fact.source_url),
            "title": _clean(fact.source_title or "", 160),
        },
    )


# ---------------------------------------------------------------- statistics and calculators


def stat_reads(log: RunLog, lang: str, snapshot: dict) -> int:
    """One read line per official indicator: the Statistics Agency's own figure and period."""
    if not snapshot.get("available"):
        return 0
    place = (snapshot.get("district") or snapshot.get("region") or {}).get("name", "")
    n = 0
    for indicator in snapshot.get("indicators", []):
        url = indicator.get("source_url")
        log.activity(
            "read",
            line(
                lang, "stat_read", label=indicator["label"], place=place, period=indicator["period"]
            ),
            url,
            phase="done",
            source="stat",
            domain=host_of(url or "") or "stat.uz",
            title=indicator.get("source_title") or "stat.uz",
            figures=[
                {
                    "label": indicator["label"],
                    "value": indicator["value"],
                    "unit": indicator["unit"],
                    "period": indicator["period"],
                    "previous": indicator.get("previous"),
                    "place": place,
                }
            ],
        )
        n += 1
    return n


def calc_figures(name: str, result: dict) -> list[dict]:
    """The headline figures of a calculator's result: (key, value, unit), copied, never computed."""
    out: list[dict] = []

    def add(key: str, value, unit: str) -> None:
        if isinstance(value, int | float) and not isinstance(value, bool):
            out.append({"key": key, "value": value, "unit": unit})

    if name == "get_plan":
        h = result.get("headline") or {}
        add("sales", h.get("expected_monthly_sales"), "uzs_month")
        add("profit", h.get("expected_monthly_profit_before_loan"), "uzs_month")
        add("break_even", h.get("break_even_customers_per_day"), "per_day")
        add("payment", h.get("monthly_loan_payment"), "uzs_month")
    elif name == "get_benchmarks" and result.get("available"):
        low_mid_high = result.get("customers_per_day") or []
        if len(low_mid_high) == 3:
            add("customers_low", low_mid_high[0], "per_day")
            add("customers_high", low_mid_high[2], "per_day")
    elif name == "compare_tax_regimes":
        cheapest = result.get("cheapest")
        for regime in result.get("regimes") or []:
            if regime.get("regime") == cheapest:
                add("tax_year", regime.get("total"), "uzs_year")
        add("sales_year", result.get("annual_sales"), "uzs_year")
    elif name == "what_if_loan":
        add("payment", result.get("monthly_payment"), "uzs_month")
        add("interest", result.get("total_interest"), "uzs")
    elif name == "set_figure_from_fact" and result.get("set"):
        unit = {"customers_per_day": "per_day", "avg_check": "uzs"}.get(result.get("figure"), "uzs")
        add(str(result.get("figure")), result.get("value"), unit)
        after = result.get("after") or {}
        add("profit", after.get("expected_monthly_profit_before_loan"), "uzs_month")
    elif name == "update_assumptions" and result.get("changed"):
        after = result.get("after") or {}
        add("profit", after.get("expected_monthly_profit_before_loan"), "uzs_month")
    return out


def calc_done(log: RunLog, lang: str, name: str, result: dict) -> None:
    """A calculator was used: which one, and its headline figures."""
    if name not in _LINES:
        return
    extra: dict = {"tool": name, "figures": calc_figures(name, result)}
    if name == "compare_tax_regimes" and result.get("cheapest"):
        extra["regime"] = result["cheapest"]
    log.activity("calc", line(lang, name), **extra)


def writing(log: RunLog, lang: str, section_id: str, title: str) -> None:
    log.activity("write", line(lang, "writing", title=title), section=section_id, title=title)
