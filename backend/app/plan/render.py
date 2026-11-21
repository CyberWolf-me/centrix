"""The plan as a printable page and as a PDF.

The page is self-contained: the Golos Text and Geologica fonts (SIL OFL, licences beside
them in fonts/) are embedded as data URLs, the
charts are inline SVG, and there are no scripts, so the browser that prints it needs no
network. Charts only plot figures already written in the plan's tables; nothing new is
worked out here beyond scaling them to the drawing.
"""

from __future__ import annotations

import base64
import re
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from markupsafe import Markup, escape

from app.lang import pick
from app.plan import fmt
from app.plan.i18n import tr

_HERE = Path(__file__).parent
_TEMPLATES = _HERE / "templates"
_FONTS = _HERE / "fonts"
# Raw HTML in the text is escaped, so narrative text can never inject markup.
_markdown = MarkdownIt("commonmark", {"html": False}).enable("table")

# Brand colours, the same as the web app's tokens (Mizon v2).
INK = "#0d1b2a"
QUIET = "#5a6878"
LINE = "#dde3ea"
LAPIS = "#c2f03a"  # brand, chart-1
SECOND = "#7c5cff"  # violet, chart-2; the pair passes the palette validator on white

# The subsets the fonts are split into, with the characters each one covers (as fontsource ships them).
_LATIN = (
    "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,"
    "U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
)
_LATIN_EXT = (
    "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,"
    "U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,"
    "U+A720-A7FF"
)
_CYRILLIC = "U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116"
_SUBSETS = (("latin-ext", _LATIN_EXT), ("cyrillic", _CYRILLIC), ("latin", _LATIN))


@lru_cache
def font_faces() -> Markup:
    """@font-face rules for both families, with the font files inlined."""
    rules = []
    for family, name, weights in (
        ("Golos Text", "golos-text", "400 900"),
        ("Geologica", "geologica", "100 900"),
    ):
        for subset, chars in _SUBSETS:
            path = _FONTS / f"{name}-{subset}-wght-normal.woff2"
            if not path.exists():
                continue
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            rules.append(
                f"@font-face{{font-family:'{family}';font-style:normal;font-display:block;"
                f"font-weight:{weights};src:url(data:font/woff2;base64,{data}) format('woff2');"
                f"unicode-range:{chars};}}"
            )
    return Markup("\n".join(rules))


# ---------------------------------------------------------------- words


def tidy(text: str) -> str:
    """Uzbek Latin as the web app writes it: o‘ and g‘ with a turned comma, ’ for the stop."""
    text = re.sub(r"([oOgG])'", "\\1\u2018", text)
    return re.sub(r"(?<=[^\W\d_])'(?=[^\W\d_])", "\u2019", text)


def _css_string(text: str) -> Markup:
    """A value for a CSS `content:` string, safe inside a <style> element."""
    clean = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("<", "\u2039")
    return Markup(f'"{clean}"')


# ---------------------------------------------------------------- figures from the tables


def _amount(cell: str) -> float | None:
    """'7 846 571 so'm' -> 7846571; '-5 949 071 UZS' -> -5949071; '42,7' or '42.7' -> 42.7."""
    match = re.search(r"-?\d[\d\s\u00a0]*(?:[.,]\d+)?", cell)
    if not match:
        return None
    raw = re.sub(r"[\s\u00a0]", "", match.group(0)).replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _section(plan: dict, section_id: str) -> dict | None:
    return next((s for s in plan["sections"] if s["id"] == section_id), None)


def _kv_value(section: dict | None, label: str) -> str | None:
    for block in (section or {}).get("blocks", []):
        if block["type"] == "kv":
            for key, value in block["items"]:
                if key == label:
                    return value
    return None


def _table(section: dict | None, title: str) -> dict | None:
    for block in (section or {}).get("blocks", []):
        if block["type"] == "table" and block.get("title") == title:
            return block
    return None


def _row(table: dict | None, label: str) -> list[str] | None:
    for row in (table or {}).get("rows", []):
        if row and row[0] == label:
            return row
    return None


def compact(value: float, lang: str) -> tuple[str, str]:
    """A figure cut to its scale for the cover: ('22,9', 'mln so'm'); in English ('22.9', 'mln UZS')."""
    som = tr(lang, "unit.uzs")
    words = (
        ("mlrd", "млрд", "bn", 1e9),
        ("mln", "млн", "mln", 1e6),
        ("ming", "тыс.", "thousand", 1e3),
    )
    mark = re.escape(fmt.decimal_mark(lang))
    for uz, ru, en, scale in words:
        if abs(value) >= scale:
            scaled = value / scale
            decimals = 0 if abs(scaled) >= 100 else 1 if abs(scaled) >= 10 else 2
            text = fmt.number(scaled, decimals, lang)
            text = re.sub(rf"{mark}0+$", "", text)
            return text.replace("-", "\u2212"), f"{pick(lang, uz, ru, en)}\u00a0{som}"
    return fmt.number(round(value), 0, lang).replace("-", "\u2212"), som


def _cover(plan: dict, lang: str) -> dict:
    """The three figures on the cover, read from the plan's own tables."""
    summary = _section(plan, "summary")
    finance = _table(_section(plan, "finance"), tr(lang, "fin.monthly_caption"))
    cost = _amount(_kv_value(summary, tr(lang, "summary.startup")) or "")
    loan_text = _kv_value(summary, tr(lang, "summary.loan"))
    loan = _amount(loan_text or "")
    after = _row(finance, tr(lang, "fin.profit_after"))
    before = _row(finance, tr(lang, "fin.profit_before"))
    row = after or before
    profit = _amount(row[2]) if row and len(row) > 2 else None
    return {
        "cost": compact(cost, lang) if cost else None,
        "loan": compact(loan, lang) if loan else None,
        "profit": compact(abs(profit), lang) if profit is not None else None,
        "loss": profit is not None and profit < 0,
        "after_loan": after is not None,
    }


# ---------------------------------------------------------------- charts


def _axis(value: float, lang: str) -> str:
    """'200 mln' on an axis: the scale word without the currency."""
    if value == 0:
        return "0"
    text, unit = compact(value, lang)
    return f"{text} {unit.split(chr(160))[0]}" if chr(160) in unit else text


def _nice_step(span: float, ticks: int = 4) -> float:
    raw = span / ticks
    power = 10 ** len(str(int(raw))) / 10 if raw >= 1 else 1
    for step in (1, 2, 2.5, 5, 10):
        if step * power >= raw:
            return step * power
    return 10 * power


def _bar(x: float, width: float, zero: float, top: float, color: str) -> str:
    """A bar from the zero line, with its far end rounded (4 px) and the base square."""
    r = min(4.0, width / 2, abs(top - zero))
    if top <= zero:  # grows up
        return (
            f'<path d="M{x:.1f},{zero:.1f} V{top + r:.1f} Q{x:.1f},{top:.1f} {x + r:.1f},{top:.1f} '
            f"H{x + width - r:.1f} Q{x + width:.1f},{top:.1f} {x + width:.1f},{top + r:.1f} "
            f'V{zero:.1f} Z" fill="{color}"/>'
        )
    return (
        f'<path d="M{x:.1f},{zero:.1f} V{top - r:.1f} Q{x:.1f},{top:.1f} {x + r:.1f},{top:.1f} '
        f"H{x + width - r:.1f} Q{x + width:.1f},{top:.1f} {x + width:.1f},{top - r:.1f} "
        f'V{zero:.1f} Z" fill="{color}"/>'
    )


def _legend(items: list[tuple[str, str]]) -> str:
    parts = "".join(
        f'<span class="key"><i style="background:{color}"></i>{escape(label)}</span>'
        for label, color in items
    )
    return f'<div class="legend">{parts}</div>'


def profit_chart(plan: dict, lang: str) -> Markup | None:
    """Monthly profit in each scenario, before and (with a loan) after the loan payment."""
    table = _table(_section(plan, "finance"), tr(lang, "fin.monthly_caption"))
    if not table:
        return None
    series = []
    for key, color in (("fin.profit_before", LAPIS), ("fin.profit_after", SECOND)):
        row = _row(table, tr(lang, key))
        if row:
            values = [_amount(cell) for cell in row[1:4]]
            if all(v is not None for v in values):
                series.append((tr(lang, key), color, row[1:4], values))
    if not series:
        return None
    names = table["columns"][1:4]

    width, height = 680, 250
    left, right, top, bottom = 64, 8, 22, 34
    values = [v for _, _, _, vs in series for v in vs]
    low, high = min(0.0, *values), max(0.0, *values)
    step = _nice_step(high - low or 1)
    low = step * (low // step) if low < 0 else 0.0
    high = step * -(-high // step) if high > 0 else step
    plot_h = height - top - bottom

    def y(v: float) -> float:
        return top + (high - v) / (high - low) * plot_h

    out = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(tr(lang, "doc.chart_profit"))}">'
    ]
    tick = low
    while tick <= high + 1e-6:
        out.append(
            f'<line x1="{left}" x2="{width - right}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" '
            f'stroke="{INK if tick == 0 else LINE}" stroke-width="{1.2 if tick == 0 else 1}"/>'
        )
        out.append(
            f'<text x="{left - 8}" y="{y(tick) + 3.5:.1f}" text-anchor="end" class="axis">'
            f"{escape(_axis(tick, lang))}</text>"
        )
        tick += step

    group_w = (width - left - right) / 3
    bar_w = min(54.0, group_w * 0.62 / len(series))
    gap = 4
    for i, name in enumerate(names):
        cx = left + group_w * i + group_w / 2
        start = cx - (bar_w * len(series) + gap * (len(series) - 1)) / 2
        for j, (_, color, cells, vs) in enumerate(series):
            x = start + j * (bar_w + gap)
            out.append(_bar(x, bar_w, y(0), y(vs[i]), color))
            label_y = y(vs[i]) - 6 if vs[i] >= 0 else y(vs[i]) + 13
            short, unit = compact(vs[i], lang)
            out.append(
                f'<text x="{x + bar_w / 2:.1f}" y="{label_y:.1f}" text-anchor="middle" class="value">'
                f"{escape(short)}</text>"
            )
        out.append(
            f'<text x="{cx:.1f}" y="{height - 10}" text-anchor="middle" class="cat">{escape(name)}</text>'
        )
    out.append("</svg>")
    unit = compact(max(abs(v) for v in values) or 1, lang)[1]
    legend = _legend([(label, color) for label, color, _, _ in series]) if len(series) > 1 else ""
    return Markup(
        f'<figure class="chart"><figcaption><b>{escape(tr(lang, "doc.chart_profit"))}</b>'
        f"<span>{escape(unit)}, {escape(tr(lang, 'unit.per_month'))}</span></figcaption>"
        f"{legend}{''.join(out)}</figure>"
    )


def balance_chart(plan: dict, lang: str) -> Markup | None:
    """What is left of the loan at the start and at the end of each year."""
    section = _section(plan, "loan")
    table = _table(section, tr(lang, "loan.schedule"))
    amount = _amount(_kv_value(section, tr(lang, "loan.amount")) or "")
    if not table or not amount:
        return None
    balances = [_amount(row[-1]) for row in table["rows"]]
    if not balances or any(b is None for b in balances):
        return None
    points = [amount, *balances]

    width, height = 680, 230
    left, right, top, bottom = 64, 24, 24, 34
    step = _nice_step(amount)
    high = step * -(-amount // step)
    plot_w, plot_h = width - left - right, height - top - bottom

    def x(i: int) -> float:
        return left + plot_w * i / (len(points) - 1)

    def y(v: float) -> float:
        return top + (high - v) / high * plot_h

    out = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(tr(lang, "doc.chart_balance"))}">'
    ]
    tick = 0.0
    while tick <= high + 1e-6:
        out.append(
            f'<line x1="{left}" x2="{width - right}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" '
            f'stroke="{INK if tick == 0 else LINE}" stroke-width="{1.2 if tick == 0 else 1}"/>'
        )
        out.append(
            f'<text x="{left - 8}" y="{y(tick) + 3.5:.1f}" text-anchor="end" class="axis">'
            f"{escape(_axis(tick, lang))}</text>"
        )
        tick += step
    line = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(points))
    area = f"{x(0):.1f},{y(0):.1f} {line} {x(len(points) - 1):.1f},{y(0):.1f}"
    out.append(f'<polygon points="{area}" fill="{LAPIS}" fill-opacity="0.1"/>')
    out.append(
        f'<polyline points="{line}" fill="none" stroke="{LAPIS}" stroke-width="2.4" '
        'stroke-linejoin="round" stroke-linecap="round"/>'
    )
    every = 1 if len(points) <= 11 else 2
    for i, v in enumerate(points):
        out.append(
            f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="4.5" fill="{LAPIS}" stroke="#fff" stroke-width="2"/>'
        )
        if i % every == 0 or i == len(points) - 1:
            if v > 0:
                out.append(
                    f'<text x="{x(i):.1f}" y="{y(v) - 10:.1f}" text-anchor="middle" class="value">'
                    f"{escape(compact(v, lang)[0])}</text>"
                )
            name = tr(lang, "doc.chart_start") if i == 0 else tr(lang, "doc.chart_year", n=i)
            out.append(
                f'<text x="{x(i):.1f}" y="{height - 10}" text-anchor="middle" class="cat">{escape(name)}</text>'
            )
    out.append("</svg>")
    unit = compact(amount, lang)[1]
    return Markup(
        f'<figure class="chart"><figcaption><b>{escape(tr(lang, "doc.chart_balance"))}</b>'
        f"<span>{escape(unit)}</span></figcaption>{''.join(out)}</figure>"
    )


# ---------------------------------------------------------------- the page


def _same(text: str) -> str:
    return text


def _words(lang: str):
    return tidy if lang == "uz" else _same


@lru_cache
def _environment(lang: str) -> Environment:
    words = _words(lang)

    # Uzbek text gets the same apostrophes as on the web page; markup stays markup.
    def finalize(value):
        if isinstance(value, Markup):
            return Markup(words(str(value)))
        if isinstance(value, str):
            return words(value)
        return value

    env = Environment(
        loader=FileSystemLoader(_TEMPLATES),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
        finalize=finalize,
        extensions=["jinja2.ext.do"],
    )
    env.filters["markdown"] = lambda text: Markup(_markdown.render(text))
    env.filters["amount"] = _amount
    return env


def render_html(plan: dict) -> str:
    """One self-contained HTML page for a plan view (services.plans.plan_view)."""
    lang = plan["language"]
    words = _words(lang)

    def t(key: str, **params) -> str:
        return words(tr(lang, key, **params))

    env = _environment(lang)
    title = words(plan["business_type"])
    place = words(plan["place"] or "")
    date = fmt.short_date(plan["date"], lang)
    running = {
        "head_left": _css_string(f"{t('doc.title')}  ·  {title}"),
        "head_right": _css_string(place),
        "foot_left": _css_string(f"{title}  ·  {date}"),
    }
    charts = {
        "finance": profit_chart(plan, lang),
        "loan": balance_chart(plan, lang),
    }
    fail = tr(lang, "loan.fail", items="").split(":")[0]
    maybe = tr(lang, "loan.ok_unknown", items="").split(";")[0]

    def status(cell: str) -> str:
        """How a bank product fits, for the marker beside its words."""
        return "fail" if cell.startswith(fail) else "maybe" if cell.startswith(maybe) else "ok"

    return env.get_template("plan.html").render(
        plan=plan,
        sections=[{**s, "blocks": _grouped(s["blocks"])} for s in plan["sections"]],
        products_title=tr(lang, "loan.products"),
        status=status,
        lang=lang,
        t=t,
        date=date,
        long_date=fmt.long_date(plan["date"], lang),
        fonts=font_faces(),
        running=running,
        cover=_cover(plan, lang),
        charts={key: value for key, value in charts.items() if value},
        # Each chart follows the table it is drawn from.
        chart_after={"finance": 0, "loan": 1},
        total_rows=("jami", "итого", "всего", "total"),
        expected_name=tr(lang, "scenario.expected"),
        disclaimers_title=tr(lang, "app.disclaimers"),
        fact_value=lambda fact: _fact_value(fact, lang),
        host=_host,
        text_note=plan.get("text_note"),
    )


# "Zararsizlik nuqtasi: kuniga 42,7 mijoz" reads best as a label with its value (as on the web).
_LABELLED = re.compile(r"^(.{3,90}?):\s+(.{1,48})$")


def _grouped(blocks: list[dict]) -> list[dict]:
    """Runs of short "label: value" sentences become one ruled list; other blocks stay."""
    out: list[dict] = []
    for block in blocks:
        match = _LABELLED.match(block["text"].strip()) if block["type"] == "text" else None
        if not match:
            out.append(block)
            continue
        pair = [match.group(1), match.group(2).rstrip(".")]
        if out and out[-1].get("grouped"):
            out[-1]["items"].append(pair)
        else:
            out.append({"type": "kv", "title": None, "items": [pair], "grouped": True})
    return out


def _fact_value(fact: dict, lang: str) -> str:
    """A recorded figure as the web page writes it: money cut to its scale, counts whole."""
    unit = (fact.get("unit") or "").strip()
    value = fact["value"]
    if unit.replace("‘", "'").replace("’", "'").lower() in ("so'm", "сум", "uzs"):
        if abs(value) >= 1e6:
            text, scale = compact(value, lang)
            return f"{text} {scale}"
        return fmt.money(value, lang)
    decimals = 0 if float(value).is_integer() or abs(value) >= 1000 else 1
    return f"{fmt.number(value, decimals, lang)} {unit}".strip()


def _host(url: str) -> str:
    match = re.match(r"https?://([^/]+)", url or "")
    return match.group(1) if match else url


class PdfUnavailable(Exception):
    """No browser could be started to print the plan."""


def render_pdf(html: str) -> bytes:
    """Print the page to A4 with a headless browser.

    The page sets its own margins, running header and footer and page numbers in CSS
    (@page margin boxes), so the browser adds nothing of its own. Uses the browser installed
    by `playwright install chromium`, or Chrome or Edge already on the machine.
    """
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as p:
        browser = None
        errors = []
        for channel in (None, "chrome", "msedge"):
            try:
                browser = p.chromium.launch(channel=channel)
                break
            except Error as error:
                errors.append(str(error).splitlines()[0])
        if browser is None:
            raise PdfUnavailable("; ".join(errors))
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            # The fonts are inline, but decoding them takes a moment.
            page.evaluate("document.fonts.ready.then(() => true)")
            return page.pdf(
                format="A4",
                print_background=True,
                prefer_css_page_size=True,
                display_header_footer=False,
            )
        finally:
            browser.close()
