"""The business plan built straight from calculator results, with no AI.

Every section is a list of blocks (text, key-value list, table, notice). The web
app and the PDF render the same blocks, so the numbers can never differ between
them. The AI later adds a narrative to each section; the tables stay ours.
"""

from __future__ import annotations

from app.market import place_label
from app.plan import fmt
from app.plan.i18n import has, tr
from app.rules import load_loan_rules, load_tax_rules
from app.rules.profile import FIGURES, profile_of

SECTION_IDS = (
    "summary",
    "business",
    "market",
    "sales",
    "operations",
    "staff",
    "startup",
    "finance",
    "taxes",
    "loan",
    "risks",
    "appendix",
)
SCENARIOS = ("bad", "expected", "good")


def text(value: str) -> dict:
    return {"type": "text", "text": value}


def notice(value: str, level: str = "warn") -> dict:
    return {"type": "notice", "level": level, "text": value}


def kv(items: list[tuple[str, str]], title: str | None = None) -> dict:
    return {"type": "kv", "title": title, "items": [list(item) for item in items]}


def table(
    columns: list[str],
    rows: list[list[str]],
    title: str | None = None,
    text_columns: tuple[int, ...] = (0,),
) -> dict:
    """`text_columns` are aligned left; all others hold numbers and are aligned right."""
    return {
        "type": "table",
        "title": title,
        "columns": columns,
        "rows": rows,
        "text_columns": list(text_columns),
    }


class _Plan:
    """One business's results with the helpers the section builders share."""

    def __init__(self, view: dict, lang: str):
        self.lang = lang
        self.business = view["business"]
        self.inputs = view["inputs"]
        self.a = view["inputs"]["assumptions"]
        self.results = view["results"]
        self.model = self.results["model"]
        self.scenarios = {s["name"]: s for s in self.model["scenarios"]}
        self.expected = self.scenarios["expected"]
        self.tax = self.results["tax"]
        self.form = self.a["legal_form"]
        self.loans = self.results["loans"]
        self.schedule = self.model["loan_schedule"]
        # Facts about the owner's point on the map (services.plans adds them when set).
        self.site = view.get("site")

    def t(self, key: str, **params) -> str:
        return tr(self.lang, key, **params)

    def money(self, value: float) -> str:
        return fmt.money(value, self.lang)

    # Numbers in the plan's language: a decimal comma in Uzbek and Russian, a point in English.
    def number(self, value: float, decimals: int = 0) -> str:
        return fmt.number(value, decimals, self.lang)

    def percent(self, fraction: float, decimals: int = 0) -> str:
        return fmt.percent(fraction, decimals, self.lang)

    def rate(self, fraction: float) -> str:
        return fmt.rate(fraction, self.lang)

    def count(self, value: float) -> str:
        return fmt.count(value, self.lang)

    def short_date(self, iso: str) -> str:
        return fmt.short_date(iso, self.lang)

    def type_name(self) -> str:
        profile = profile_of(self.business)
        return profile.names[self.lang] if profile else self.business["business_type"]

    def location(self) -> str:
        place = place_label(self.business["district"], self.business["region"], self.lang)
        return place or self.t("not_given")

    def regime(self, form: str, code: str) -> dict:
        return next(r for r in self.tax[form]["regimes"] if r["regime"] == code)

    def notice_text(self, code: str, params: dict) -> str | None:
        """A warning from the calculators as a sentence, or None if we have no wording."""
        key = f"risk.{code}"
        if not has(key):
            return None
        p = dict(params)
        for name in ("profit", "payment", "gap", "ceiling", "ceiling_a", "ceiling_b"):
            if name in p:
                p[name] = self.money(p[name])
        if "share" in p:
            p["share"] = self.percent(p["share"])
        if "day_of_year" in p:
            year = int(self.a["on_date"][:4])
            p["date"] = fmt.day_of_year(p["day_of_year"], year, self.lang)
        return self.t(key, **p)


# ---------------------------------------------------------------- sections


def _summary(p: _Plan) -> list[dict]:
    f = p.model["funding"]
    items = [
        (p.t("summary.type"), p.type_name()),
        (p.t("summary.form"), p.t(f"form.{p.form}")),
        (p.t("summary.stage"), p.t(f"stage.{p.business['stage']}")),
        (p.t("summary.location"), p.location()),
    ]
    if f["startup_total"]:
        items.append((p.t("summary.startup"), p.money(f["startup_total"])))
        items.append((p.t("summary.own"), p.money(f["own_funds"])))
        if f["own_share"] is not None:
            items.append((p.t("summary.own_share"), p.percent(f["own_share"], 1)))
    loan = p.a["loan"]
    if loan:
        items.append((p.t("summary.loan"), p.money(loan["amount"])))
        items.append(
            (
                p.t("summary.loan_terms"),
                p.t(
                    "summary.loan_terms_value",
                    term=loan["term_months"],
                    rate=p.rate(loan["annual_rate"]),
                ),
            )
        )
        items.append((p.t("summary.payment"), p.money(p.expected["loan_payment"])))
        if p.inputs["collateral_value"]:
            items.append((p.t("summary.collateral"), p.money(p.inputs["collateral_value"])))
    else:
        items.append((p.t("summary.loan"), p.t("summary.no_loan")))
    if f["gap"]:
        items.append((p.t("startup.gap"), p.money(f["gap"])))
    items.append((p.t("summary.sales"), p.money(p.expected["sales"])))
    items.append((p.t("summary.profit"), p.money(p.expected["profit_before_loan"])))
    if p.model["break_even_customers_per_day"] is not None:
        items.append(
            (p.t("summary.break_even"), p.number(p.model["break_even_customers_per_day"], 1))
        )
    return [kv(items)]


def _business(p: _Plan) -> list[dict]:
    description = p.business["description"].strip()
    blocks = [
        kv(
            [
                (p.t("summary.type"), p.type_name()),
                (p.t("summary.form"), p.t(f"form.{p.form}")),
                (p.t("summary.stage"), p.t(f"stage.{p.business['stage']}")),
                (p.t("summary.location"), p.location()),
            ]
        )
    ]
    if description:
        blocks.append({"type": "quote", "title": p.t("business.description"), "text": description})
    else:
        blocks.append(notice(p.t("business.no_description"), "info"))
    return blocks


def _site(p: _Plan) -> list[dict]:
    """What is around the owner's point on the map: counts are minimums, people an estimate."""
    site = p.site
    if not site:
        return []

    def words(text: str | None) -> str | None:
        # The plan writes Uzbek with the plain apostrophe throughout; other languages keep theirs.
        if text is None or p.lang != "uz":
            return text
        return text.replace("‘", "'").replace("’", "'")

    radius = p.count(site["radius"])
    if site["competitor_kinds"]:
        rivals = (
            p.t(
                "market.site_competitors",
                kinds=", ".join(words(k) for k in site["competitor_kinds"]),
            ),
            p.t("market.site_at_least", n=p.count(site["competitors"])),
        )
    else:
        # A kind the open map has no category for: no count, and the plan says so.
        rivals = (p.t("market.site_competitors_none"), p.t("none"))
    items = [
        rivals,
        (
            p.t("market.site_complements"),
            p.t("market.site_at_least", n=p.count(site["complements"])),
        ),
        (p.t("market.site_residents"), p.t("market.site_about", n=p.number(site["residents"]))),
    ]
    blocks = [kv(items, title=p.t("market.site_title", radius=radius))]
    if site["nearest"]:
        rows = [
            [
                words(item["name"]) or p.t("market.site_unnamed"),
                words(item["category_name"]),
                p.t("market.site_metres", n=p.count(item["distance_m"])),
            ]
            for item in site["nearest"]
        ]
        blocks.append(
            table(
                [p.t("market.site_name"), p.t("market.site_kind"), p.t("market.site_distance")],
                rows,
                title=p.t("market.site_nearest"),
                text_columns=(0, 1),
            )
        )
    date = p.short_date(site["date"]) if site.get("date") else "—"
    pop_date = p.short_date(site["population_date"]) if site.get("population_date") else "—"
    blocks.append(notice(p.t("market.site_note", date=date, pop_date=pop_date), "info"))
    return blocks


def _host(url: str | None) -> str:
    host = (url or "").split("//", 1)[-1].split("/", 1)[0]
    return host.removeprefix("www.")


def _custom_market(p: _Plan, custom: dict) -> list[dict]:
    """A kind the owner named: where each typical figure comes from, then what to check."""
    figures = custom.get("figures") or {}
    items = []
    for name in FIGURES:
        found = figures.get(name) or {}
        source = found.get("source") or "owner"
        if source == "research":
            value = p.t("market.from_research", source=_host(found.get("url")) or "—")
        else:
            value = p.t(f"market.from_{source}")
        items.append((p.t(f"market.figure.{name}"), value))
    blocks = [kv(items, title=p.t("market.sources_title"))]
    if any((figures.get(n) or {}).get("source") == "rough" for n in FIGURES):
        blocks.append(notice(p.t("market.rough_note"), "info"))
    notes = [note.get(p.lang) or note.get("uz") or "" for note in custom.get("notes") or []]
    if notes := [n for n in notes if n]:
        blocks.append({"type": "list", "title": p.t("market.good_to_know"), "items": notes})
    return blocks


def _market(p: _Plan) -> list[dict]:
    site = _site(p)
    custom = p.business.get("custom")
    if custom:
        return [*site, *_custom_market(p, custom)]
    bench = p.results.get("benchmark")
    if not bench:
        return site or [notice(p.t("market.no_data"), "info")]

    def span(low: float, high: float, as_money: bool) -> str:
        f = p.money if as_money else fmt.count
        return p.t("market.range", low=f(low), high=f(high))

    items = [
        (
            p.t("market.customers_range"),
            span(bench["customers_per_day"][0], bench["customers_per_day"][2], False),
        ),
        (p.t("market.check_range"), span(bench["avg_check"][0], bench["avg_check"][2], True)),
    ]
    if bench["startup_cost"]:
        items.append(
            (
                p.t("market.startup_range"),
                span(bench["startup_cost"]["low"], bench["startup_cost"]["high"], True),
            )
        )
    return [
        *site,
        kv(items, title=p.t("market.benchmark_title")),
        notice(p.t("market.benchmark_note"), "info"),
    ]


def _scenario_table(p: _Plan, rows: list[tuple[str, callable]], title: str | None = None) -> dict:
    columns = [p.t("sales.metric")] + [p.t(f"scenario.{name}") for name in SCENARIOS]
    body = [[label] + [get(p.scenarios[name]) for name in SCENARIOS] for label, get in rows]
    return table(columns, body, title)


def _sales(p: _Plan) -> list[dict]:
    return [
        _scenario_table(
            p,
            [
                (p.t("sales.customers"), lambda s: p.count(s["customers_per_day"])),
                (p.t("sales.check"), lambda s: p.money(p.a["avg_check"])),
                (p.t("sales.days"), lambda s: str(p.a["open_days_per_month"])),
                (p.t("sales.month"), lambda s: p.money(s["sales"])),
                (p.t("sales.year"), lambda s: p.money(s["annual_sales"])),
            ],
        )
    ]


def _operations(p: _Plan) -> list[dict]:
    return [
        kv(
            [
                (p.t("ops.rent"), p.money(p.a["monthly_rent"])),
                (p.t("ops.other"), p.money(p.a["monthly_other_costs"])),
                (p.t("ops.cogs"), p.percent(p.a["cogs_share"])),
                (p.t("ops.days"), str(p.a["open_days_per_month"])),
            ]
        )
    ]


def _staff(p: _Plan) -> list[dict]:
    employees = p.a["employees"]
    payroll = p.a["monthly_payroll"]
    used = p.regime(p.form, p.expected["tax_regime"])
    social = sum(line["amount"] for line in used["lines"] if line["code"].startswith("social_tax"))
    items = [
        (p.t("staff.count"), f"{employees} {p.t('unit.people')}"),
        (p.t("staff.payroll"), p.money(payroll)),
    ]
    if employees:
        items.append((p.t("staff.avg_wage"), p.money(payroll / employees)))
    items.append((p.t("staff.social"), p.money(social)))
    items.append((p.t("staff.pit"), p.money(p.tax[p.form]["pit_withheld_from_wages"])))
    return [kv(items), notice(p.t("staff.pit_note"), "info")]


def _startup(p: _Plan) -> list[dict]:
    f = p.model["funding"]
    if not f["startup_total"]:
        return [notice(p.t("startup.none"), "info")]
    rows = []
    for item in p.a["startup_costs"]:
        key = f"startup.item.{item['item']}"
        rows.append([p.t(key) if has(key) else item["item"], p.money(item["amount"])])
    rows.append([p.t("startup.total"), p.money(f["startup_total"])])
    funding = [
        [p.t("startup.own"), p.money(f["own_funds"])],
        [p.t("startup.loan"), p.money(f["loan_amount"])],
    ]
    if f["gap"]:
        funding.append([p.t("startup.gap"), p.money(f["gap"])])
    blocks = [
        table([p.t("startup.item"), p.t("startup.amount")], rows),
        table([p.t("startup.source"), p.t("startup.amount")], funding),
    ]
    if p.loans and p.loans.get("for_gap"):
        blocks += _gap_banks(p)
    elif not p.a["loan"] and f["own_funds"] >= f["startup_total"]:
        blocks.append(notice(p.t("startup.enough"), "info"))
    return blocks


def _rate_range(p: _Plan, r: dict) -> str:
    if r["rate_max"] in (None, r["rate_min"]):
        return p.rate(r["rate_min"])
    return f"{p.rate(r['rate_min'])}–{p.rate(r['rate_max'])}"


GAP_BANKS_SHOWN = 5


def _gap_banks(p: _Plan) -> list[dict]:
    """No loan asked, but the start is not covered: the banks that would lend the missing part.

    Options the owner may take; the plan's profit figures stay without a loan.
    """
    gap = p.money(p.loans["gap"])
    blocks = [text(p.t("startup.gap_note", gap=gap))]
    fits = [r for r in p.loans["results"] if r["eligible"]][:GAP_BANKS_SHOWN]
    if fits:
        blocks.append(
            table(
                [p.t("loan.bank"), p.t("loan.product"), p.t("loan.product_rate")],
                [
                    [
                        r["bank"],
                        r["product"] + (p.t("loan.state") if r["state_programme"] else ""),
                        _rate_range(p, r),
                    ]
                    for r in fits
                ],
                title=p.t("startup.gap_banks", gap=gap),
                text_columns=(0, 1),
            )
        )
    return blocks


def _finance(p: _Plan) -> list[dict]:
    rows = [
        (p.t("sales.customers"), lambda s: p.count(s["customers_per_day"])),
        (p.t("fin.sales"), lambda s: p.money(s["sales"])),
        (p.t("fin.cogs"), lambda s: p.money(s["cost_of_goods"])),
        (p.t("fin.payroll"), lambda s: p.money(s["payroll"])),
        (p.t("fin.rent_other"), lambda s: p.money(s["rent_and_other"])),
        (p.t("fin.taxes"), lambda s: p.money(s["taxes"])),
        (p.t("fin.profit_before"), lambda s: p.money(s["profit_before_loan"])),
    ]
    if p.a["loan"]:
        rows += [
            (p.t("fin.payment"), lambda s: p.money(s["loan_payment"])),
            (p.t("fin.profit_after"), lambda s: p.money(s["profit_after_loan"])),
            (p.t("fin.cover"), lambda s: p.number(s["payment_cover"], 2)),
        ]
    blocks = [_scenario_table(p, rows, title=p.t("fin.monthly_caption"))]

    lines = []
    if p.model["break_even_customers_per_day"] is not None:
        lines.append(p.t("fin.break_even", n=p.number(p.model["break_even_customers_per_day"], 1)))
    if p.model["break_even_with_loan_customers_per_day"] is not None:
        lines.append(
            p.t(
                "fin.break_even_loan",
                n=p.number(p.model["break_even_with_loan_customers_per_day"], 1),
            )
        )
    if p.model["funding"]["startup_total"]:
        if p.model["payback_months"] is not None:
            lines.append(p.t("fin.payback", n=p.number(p.model["payback_months"], 1)))
        else:
            lines.append(p.t("fin.no_payback"))
    blocks += [text(line) for line in lines]
    return blocks


def _taxes(p: _Plan) -> list[dict]:
    codes = ("turnover_tax", "simplified_vat", "general")

    def cell(form: str, code: str) -> str:
        r = p.regime(form, code)
        return p.money(r["total"]) if r["available"] else p.t("tax.unavailable")

    compare = table(
        [p.t("tax.regime"), p.t("form.yatt"), p.t("form.mchj")],
        [[p.t(f"regime.{code}"), cell("yatt", code), cell("mchj", code)] for code in codes],
        title=p.t("tax.per_year"),
    )
    used_code = p.expected["tax_regime"]
    used = p.regime(p.form, used_code)
    cheapest = p.tax[p.form]["cheapest"]
    summary = kv(
        [
            (p.t("summary.form"), p.t(f"form.{p.form}")),
            (p.t("tax.chosen"), p.t(f"regime.{used_code}")),
            (p.t("tax.annual"), p.money(used["total"])),
            (p.t("tax.cheapest"), p.t(f"regime.{cheapest}") if cheapest else p.t("none")),
        ]
    )
    breakdown = table(
        [p.t("tax.line"), p.t("startup.amount")],
        [[p.t(f"taxline.{line['code']}"), p.money(line["amount"])] for line in used["lines"]],
        title=p.t("tax.breakdown"),
    )
    blocks = [
        text(p.t("tax.compare_note", sales=p.money(p.expected["annual_sales"]))),
        compare,
        summary,
        breakdown,
    ]
    for w in p.tax[p.form]["warnings"]:
        sentence = p.notice_text(w["code"], w["params"])
        if sentence:
            blocks.append(notice(sentence))
    deadlines = [p.t(f"tax.deadline.{used_code}"), p.t("tax.deadline.social")]
    blocks.append({"type": "list", "title": p.t("tax.deadlines"), "items": deadlines})
    return blocks


def _loan_status(p: _Plan, result: dict) -> str:
    def names(status: str, prefix: str) -> str:
        found = [p.t(f"{prefix}.{c['code']}") for c in result["checks"] if c["status"] == status]
        return ", ".join(found)

    if not result["eligible"]:
        return p.t("loan.fail", items=names("fail", "check"))
    unknown = names("unknown", "checkname")
    return p.t("loan.ok_unknown", items=unknown) if unknown else p.t("loan.ok")


def _yearly_schedule(p: _Plan) -> dict:
    rows = []
    months = p.schedule["rows"]
    for start in range(0, len(months), 12):
        year = months[start : start + 12]
        rows.append(
            [
                str(start // 12 + 1),
                p.money(sum(m["payment"] for m in year)),
                p.money(sum(m["interest"] for m in year)),
                p.money(sum(m["principal"] for m in year)),
                p.money(year[-1]["balance"]),
            ]
        )
    return table(
        [
            p.t("loan.year"),
            p.t("loan.paid"),
            p.t("loan.of_interest"),
            p.t("loan.of_principal"),
            p.t("loan.balance"),
        ],
        rows,
        title=p.t("loan.schedule"),
    )


def _loan(p: _Plan) -> list[dict]:
    loan = p.a["loan"]
    if not loan:
        if p.loans and p.loans.get("for_gap"):
            gap = p.money(p.loans["gap"])
            return [notice(p.t("loan.for_gap", gap=gap), "info")]
        return [notice(p.t("summary.no_loan"), "info")]
    s = p.schedule
    items = [
        (p.t("loan.amount"), p.money(loan["amount"])),
        (p.t("loan.rate"), p.rate(loan["annual_rate"])),
        (p.t("loan.term"), f"{loan['term_months']} {p.t('unit.month')}"),
        (p.t("loan.method"), p.t(f"method.{loan['method']}")),
        (p.t("loan.purpose"), p.t(f"purpose.{p.inputs['loan_purpose']}")),
        (p.t("loan.payment"), p.money(s["max_payment"])),
    ]
    if loan["grace_months"]:
        items.insert(3, (p.t("loan.grace"), f"{loan['grace_months']} {p.t('unit.month')}"))
        items.append((p.t("loan.grace_payment"), p.money(s["grace_payment"])))
    items += [
        (p.t("loan.interest"), p.money(s["total_interest"])),
        (p.t("loan.total"), p.money(s["total_paid"])),
        (p.t("loan.ear"), p.percent(s["effective_annual_rate"], 1)),
        (p.t("loan.typical_collateral"), p.money(p.loans["typical_collateral_needed"])),
    ]
    products = table(
        [
            p.t("loan.bank"),
            p.t("loan.product"),
            p.t("loan.product_rate"),
            p.t("loan.product_payment"),
            p.t("loan.status"),
        ],
        [
            [
                r["bank"],
                r["product"] + (p.t("loan.state") if r["state_programme"] else ""),
                _rate_range(p, r),
                p.money(r["payment_at_rate_max"])
                if r["payment_at_rate_max"] is not None
                else p.t("none"),
                _loan_status(p, r),
            ]
            for r in p.loans["results"]
        ],
        title=p.t("loan.products"),
        text_columns=(0, 1, 4),
    )
    checked = p.short_date(load_loan_rules().checked.isoformat())
    return [
        kv(items),
        _yearly_schedule(p),
        products,
        notice(p.t("loan.indicative", date=checked), "info"),
        notice(p.t("loan.dscr_note"), "info"),
    ]


def _risks(p: _Plan) -> list[dict]:
    blocks = []
    need = (
        p.model["break_even_with_loan_customers_per_day"] or p.model["break_even_customers_per_day"]
    )
    expected = p.expected["customers_per_day"]
    if need:
        if expected >= need:
            margin = p.percent(expected / need - 1)
            blocks.append(
                notice(
                    p.t(
                        "risk.safety_margin",
                        expected=p.count(expected),
                        need=p.number(need, 1),
                        margin=margin,
                    ),
                    "info",
                )
            )
        else:
            blocks.append(
                notice(
                    p.t(
                        "risk.below_break_even",
                        expected=p.count(expected),
                        need=p.number(need, 1),
                    )
                )
            )

    seen = set()
    for w in p.model["warnings"] + p.tax[p.form]["warnings"]:
        if w["code"] in seen:
            continue
        seen.add(w["code"])
        sentence = p.notice_text(w["code"], w["params"])
        if sentence:
            blocks.append(notice(sentence))

    if p.loans and not any(r["eligible"] for r in p.loans["results"]):
        blocks.append(notice(p.t("risk.no_eligible_loans")))
    if not any(b["level"] == "warn" for b in blocks):
        blocks.append(notice(p.t("risk.none"), "info"))
    return blocks


def _appendix(p: _Plan) -> list[dict]:
    a = p.a
    customers = a["customers_per_day"]
    rows = [
        [p.t("app.on_date"), p.short_date(a["on_date"])],
        [p.t("summary.form"), p.t(f"form.{p.form}")],
        [p.t("sales.check"), p.money(a["avg_check"])],
        *[
            [f"{p.t('sales.customers')} — {p.t(f'scenario.{name}')}", p.count(customers[name])]
            for name in SCENARIOS
        ],
        [p.t("sales.days"), str(a["open_days_per_month"])],
        [p.t("ops.cogs"), p.percent(a["cogs_share"])],
        [p.t("app.vat_share"), p.percent(a["purchases_share_from_vat_payers"])],
        [p.t("staff.count"), str(a["employees"])],
        [p.t("staff.payroll"), p.money(a["monthly_payroll"])],
        [p.t("ops.rent"), p.money(a["monthly_rent"])],
        [p.t("ops.other"), p.money(a["monthly_other_costs"])],
        [p.t("summary.own"), p.money(a["own_funds"])],
        [p.t("app.business_age"), f"{p.inputs['business_age_months']} {p.t('unit.month')}"],
    ]
    if a["loan"]:
        rows += [
            [p.t("loan.amount"), p.money(a["loan"]["amount"])],
            [p.t("loan.rate"), p.rate(a["loan"]["annual_rate"])],
            [p.t("loan.term"), f"{a['loan']['term_months']} {p.t('unit.month')}"],
            [p.t("summary.collateral"), p.money(p.inputs["collateral_value"])],
        ]

    tax_rules = load_tax_rules()
    loan_rules = load_loan_rules()
    sources = [
        [
            p.t("app.tax_rules"),
            p.t("app.tax_rules_value", date=p.short_date(tax_rules.checked.isoformat())),
        ],
        [p.t("app.bhm"), p.money(p.tax[p.form]["bhm"])],
        [
            p.t("app.loan_rules"),
            p.t("app.loan_rules_value", date=p.short_date(loan_rules.checked.isoformat())),
        ],
        [
            p.t("app.benchmarks"),
            p.t("app.benchmarks_custom" if p.business.get("custom") else "app.benchmarks_value"),
        ],
    ]
    today = p.short_date(tax_rules.checked.isoformat())
    return [
        table([p.t("app.assumption"), p.t("app.value")], rows, title=p.t("app.assumptions")),
        table(
            [p.t("app.source"), p.t("app.detail")],
            sources,
            title=p.t("app.sources"),
            text_columns=(0, 1),
        ),
        {
            "type": "list",
            "title": p.t("app.disclaimers"),
            "items": [
                p.t("disclaimer.tax", date=today),
                p.t("disclaimer.loan"),
                p.t("disclaimer.ai"),
            ],
        },
    ]


_BUILDERS = {
    "summary": _summary,
    "business": _business,
    "market": _market,
    "sales": _sales,
    "operations": _operations,
    "staff": _staff,
    "startup": _startup,
    "finance": _finance,
    "taxes": _taxes,
    "loan": _loan,
    "risks": _risks,
    "appendix": _appendix,
}


def build_sections(view: dict, lang: str | None = None) -> list[dict]:
    """All twelve sections for a business view (as returned by services.businesses.view)."""
    lang = lang or view["business"]["language"]
    plan = _Plan(view, lang)
    return [
        {
            "id": section_id,
            "number": index,
            "title": plan.t(f"sec.{section_id}"),
            "blocks": _BUILDERS[section_id](plan),
        }
        for index, section_id in enumerate(SECTION_IDS, start=1)
    ]
