"""A review of someone's money made without the AI: calculators, rules and the dated products
file, reported through the same events as the AI review (docs/SPEC-money.md, section 5).

The stages are separate functions so the AI review (`app.agent.review`) can reuse them: it
reads and sorts the statement the same way, researches offers on the web instead of taking
them from the file, and lets the model write the proposals that `candidates()` finds. Every
figure in a proposal comes from a calculator in `app.money.calc`, a ledger row or a rules file.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field, replace
from datetime import date
from urllib.parse import urlparse

from sqlalchemy import select

from app import actions
from app.actions.base import ActionError
from app.agent.runs import RunLog
from app.agent.tools import ToolContext
from app.config import get_settings
from app.lang import pick
from app.money import rules, view
from app.money.calc import debt as debt_calc
from app.money.calc import deposit as deposit_calc
from app.money.models import Offer, Txn
from app.plan import fmt
from app.proposals import service as proposals

SCAN_BATCH = 8
SORT_BATCH = 12
YEAR = 12


@dataclass
class Candidate:
    """Something worth proposing, with every figure the words may use."""

    kind: str
    action: dict
    title: str
    steps: dict
    impact_monthly: int = 0
    impact_yearly: int = 0
    impact_label: str = ""
    risks: list[str] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)
    confidence: str = "high"
    # What the proposal is about, as plain data: handed to the AI when it writes the words.
    facts: dict = field(default_factory=dict)
    author: str = "rules"  # "agent" once the model has written the words


@dataclass
class Analysis:
    """The workspace as the calculators see it, and its rows."""

    overview: dict
    txns: list[Txn]

    @property
    def profile(self) -> dict:
        return self.overview.get("profile") or {}

    @property
    def series(self) -> list[dict]:
        """The monthly payments still running (not stopped in the practice bank)."""
        return [s for s in self.overview.get("recurring") or [] if not s.get("cancelled")]

    @property
    def findings(self) -> list[dict]:
        tax = self.overview.get("tax") or {}
        return [f for f in tax.get("findings") or [] if isinstance(f, dict)]


# The review being made on this thread, and the reviews asked to skip their pauses ("Skip" on
# the screen): the work is the same, only the pacing for the eye is dropped.
CURRENT = threading.local()
_HURRY: set[int] = set()


def hurry(run_id: int) -> None:
    _HURRY.add(run_id)


def done_with(run_id: int) -> None:
    _HURRY.discard(run_id)


def _hurried() -> bool:
    return getattr(CURRENT, "run_id", None) in _HURRY


def _pause(seconds: float) -> None:
    """Wait `seconds`, in short slices, so a skip ends the wait at once."""
    end = time.monotonic() + seconds
    while not _hurried():
        left = end - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(0.1, left))


def _step_seconds() -> float:
    return get_settings().example_step_seconds


def _figure(label: str, value, unit: str, key: str | None = None) -> dict:
    out = {"label": label, "value": value, "unit": unit}
    if key:
        out["key"] = key
    return out


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.")


# ---------------------------------------------------------------- read and sort


def analyse(ctx: ToolContext) -> Analysis:
    txns = ctx.db.scalars(
        select(Txn).where(Txn.business_id == ctx.business.id).order_by(Txn.date, Txn.id)
    ).all()
    return Analysis(overview=view.overview(ctx.db, ctx.business, ctx.lang), txns=list(txns))


def scan(log: RunLog, ctx: ToolContext, analysis: Analysis, pause: float) -> None:
    """Read the statement, a few rows at a time."""
    lang = ctx.lang
    log.step("read")
    rows = [t for t in analysis.txns if t.source == "statement"] or analysis.txns
    total = len(rows)
    if not total:
        log.activity(
            "note",
            pick(
                lang,
                "Ko'chirmada hali to'lovlar yo'q.",
                "В выписке пока нет платежей.",
                "There are no payments in the statement yet.",
            ),
            topic="statement",
        )
        return
    first, last = rows[0].date.isoformat(), rows[-1].date.isoformat()
    for start in range(0, total, SCAN_BATCH):
        batch = rows[start : start + SCAN_BATCH]
        done = start + len(batch)
        log.activity(
            "scan",
            pick(
                lang,
                f"Ko'chirmani o'qiyapman: {done} / {total} qator",
                f"Читаю выписку: {done} из {total} строк",
                f"Reading the statement: {done} of {total} lines",
            ),
            topic="statement",
            rows=[
                {
                    "id": t.id,
                    "date": t.date.isoformat(),
                    "counterparty": t.counterparty or t.note,
                    "amount": t.amount,
                    "direction": t.direction,
                }
                for t in batch
            ],
            done=done,
            total=total,
        )
        _pause(pause / 4)
    log.activity(
        "note",
        pick(
            lang,
            f"{total} ta to'lov, {fmt.short_date(first, lang)} dan {fmt.short_date(last, lang)} gacha.",
            f"{total} платежей, с {fmt.short_date(first, lang)} по {fmt.short_date(last, lang)}.",
            f"{total} payments, from {fmt.short_date(first, lang)} to {fmt.short_date(last, lang)}.",
        ),
        topic="statement",
    )
    _pause(pause / 2)


def _rent_question(log: RunLog, ctx: ToolContext, analysis: Analysis) -> None:
    """Money that looks like rent is the one thing worth asking about: tax depends on it."""
    lang = ctx.lang
    series = [s for s in analysis.series if s.get("direction") == "in" and s.get("kind") == "rent"]
    if not series:
        return
    first = series[0]
    ids = first.get("txn_ids") or []
    row = next((t for t in reversed(analysis.txns) if t.id in ids), None)
    if row is None:
        return
    amount = fmt.money(first["amount"], lang)
    log.activity(
        "ask",
        pick(
            lang,
            f"{first['counterparty']} har oy {amount} yuboradi. Bu ijara haqimi?",
            f"{first['counterparty']} каждый месяц присылает {amount}. Это плата за аренду?",
            f"{first['counterparty']} sends you {amount} every month. Is this rent?",
        ),
        topic="statement",
        question_id=f"rent-{row.id}",
        txn_id=row.id,
        options=[
            {
                "id": "rent_income",
                "label": pick(lang, "Ha, ijara", "Да, аренда", "Yes, rent"),
            },
            {
                "id": "family",
                "label": pick(lang, "Yo'q, yaqinlarim", "Нет, от близких", "No, family"),
            },
            {
                "id": "transfer_in",
                "label": pick(lang, "Yo'q, qarz qaytdi", "Нет, возврат долга", "No, a debt repaid"),
            },
        ],
    )


def sort(log: RunLog, ctx: ToolContext, analysis: Analysis, pause: float) -> None:
    """Show each row's category, then the payments that repeat."""
    lang = ctx.lang
    log.step("sort")
    rows = analysis.txns
    total = len(rows)
    sure = 0
    for start in range(0, total, SORT_BATCH):
        batch = rows[start : start + SORT_BATCH]
        sure += sum(1 for t in batch if not t.needs_review)
        done = start + len(batch)
        log.activity(
            "classify",
            pick(
                lang,
                f"To'lovlarni toifalarga ajratyapman: {done} / {total}",
                f"Раскладываю платежи по категориям: {done} из {total}",
                f"Sorting the payments into categories: {done} of {total}",
            ),
            topic="statement",
            rows=[
                {
                    "id": t.id,
                    "category": t.category,
                    "lane": t.lane,
                    "confidence": round(t.confidence, 2),
                }
                for t in batch
            ],
            sorted_share=round(sure / total, 3),
        )
        _pause(pause / 4)
    series = analysis.series
    if series:
        log.activity(
            "recurring",
            pick(
                lang,
                f"{len(series)} ta doimiy to'lov topdim.",
                f"Нашёл {len(series)} регулярных платежей.",
                f"I found {len(series)} payments that repeat every month.",
            ),
            topic="statement",
            series=[
                {
                    "key": s["key"],
                    "counterparty": s["counterparty"],
                    "amount": s["amount"],
                    "kind": s["kind"],
                    "times": s["times"],
                }
                for s in series
            ],
        )
        _pause(pause)
    _rent_question(log, ctx, analysis)
    _pause(pause)


# ---------------------------------------------------------------- offers


def offer_fact(offer: Offer) -> dict:
    return {
        "id": offer.id,
        "kind": offer.kind,
        "bank": offer.bank,
        "name": offer.name,
        "rate": offer.rate,
        "term_months": offer.term_months,
        "flexible": offer.flexible,
        "url": offer.url,
        "as_of": offer.as_of.isoformat() if offer.as_of else None,
        "source": offer.source,
    }


def known_offers(ctx: ToolContext, kind: str | None = None) -> list[Offer]:
    query = select(Offer).where(Offer.business_id == ctx.business.id).order_by(Offer.id)
    if kind:
        query = query.where(Offer.kind == kind)
    return list(ctx.db.scalars(query))


def offers_from_file(
    log: RunLog, ctx: ToolContext, pause: float, kinds: tuple[str, ...] = ("deposit", "loan")
) -> list[Offer]:
    """The products the banks publish, from our dated file: only rates read on the bank's own
    page. A product already known for this workspace (found on the web, or listed before) is
    not listed twice."""
    lang = ctx.lang
    log.step("research")
    products = []
    if "deposit" in kinds:
        products += rules.load_deposits()
    if "loan" in kinds:
        products += rules.load_loans()
    known = known_offers(ctx)
    have = {(o.kind, o.bank, o.name, o.term_months) for o in known}
    # A product read on the bank's page in this review replaces our dated copy of it.
    fresh = {(o.kind, _host(o.url), o.term_months) for o in known if o.source == "web"}
    products = [
        p
        for p in products
        if p.verified
        and (p.kind, p.bank, p.name, p.term_months) not in have
        and (p.kind, _host(p.url), p.term_months) not in fresh
    ]
    if not products:
        return known
    as_of = max((p.as_of for p in products if p.as_of), default=date.today())
    sites = sorted({_host(p.url) for p in products if p.url})
    # After a research on the web the list only fills the gaps: its products go straight into
    # the table, without a second round of opening pages.
    quiet = any(o.source == "web" for o in known)
    if not quiet:
        _open_saved_list(log, lang, as_of, sites)
        _pause(pause)
    seen_pages: set[str] = set()
    for product in products:
        offer = _saved_offer(ctx, product, as_of)
        when = fmt.short_date((product.as_of or as_of).isoformat(), lang)
        if not quiet and product.url and product.url not in seen_pages:
            seen_pages.add(product.url)
            log.activity(
                "read",
                pick(
                    lang,
                    f"{_host(product.url)} sahifasi, {when} kuni o'qilgan nusxa.",
                    f"Страница {_host(product.url)}, копия от {when}.",
                    f"The page at {_host(product.url)}, my copy from {when}.",
                ),
                url=product.url,
                topic="web",
                domain=_host(product.url),
                title=f"{product.bank}: {product.name}",
                excerpt=product.quote,
                trusted=True,
            )
            _pause(pause / 2)
        rate = fmt.rate(product.rate / 100, lang)
        log.activity(
            "offer",
            pick(
                lang,
                f"{product.bank}, «{product.name}»: yillik {rate}.",
                f"{product.bank}, «{product.name}»: {rate} годовых.",
                f"{product.bank}, “{product.name}”: {rate} a year.",
            ),
            url=product.url,
            topic="offers",
            offer=offer_fact(offer),
            quote=product.quote,
        )
        _pause(pause / 2)
    ctx.db.commit()
    return known_offers(ctx)


def _open_saved_list(log: RunLog, lang: str, as_of: date, sites: list[str]) -> None:
    log.activity(
        "search",
        pick(
            lang,
            f"Banklar sahifalaridan saqlangan ro'yxatni ochyapman ({fmt.short_date(as_of.isoformat(), lang)} holatiga).",
            f"Открываю сохранённый список со страниц банков (на {fmt.short_date(as_of.isoformat(), lang)}).",
            f"Opening my saved list from the banks' pages (as of {fmt.short_date(as_of.isoformat(), lang)}).",
        ),
        topic="web",
        query=pick(
            lang,
            "omonat va kredit stavkalari",
            "ставки по вкладам и кредитам",
            "deposit and loan rates",
        ),
        sites=sites,
    )


def _saved_offer(ctx: ToolContext, product, as_of: date) -> Offer:
    offer = Offer(
        business_id=ctx.business.id,
        run_id=ctx.run_id,
        kind=product.kind,
        bank=product.bank,
        name=product.name,
        rate=product.rate,
        term_months=product.term_months,
        min_amount=product.min_amount,
        max_amount=product.max_amount,
        flexible=product.flexible,
        capitalised=product.capitalised,
        url=product.url,
        as_of=product.as_of or as_of,
        source="file",
        note=product.note,
    )
    ctx.db.add(offer)
    ctx.db.flush()
    return offer


def ranked_deposits(analysis: Analysis, offers: list[Offer]) -> list[dict]:
    """The deposits the idle money fits, best first. Money kept for a goal must be free by
    its date: then only open-ended deposits and terms that end before it are compared."""
    amount = (analysis.overview.get("idle") or {}).get("idle") or 0
    ranked = deposit_calc.rank(offers, amount) if amount > 0 else []
    months = int((analysis.profile.get("goal") or {}).get("months") or 0)
    if months:
        ranked = [r for r in ranked if r["flexible"] or (r["term_months"] or 0) <= months] or ranked
    return ranked


# ---------------------------------------------------------------- count


def first_figures(log: RunLog, ctx: ToolContext, analysis: Analysis, pause: float) -> None:
    """Right after sorting, what the statement alone says: idle money, the debt load, the
    estimate (for a business: its tax and the cash ahead). None of it needs the research, so
    the first results are on screen while the banks' pages are still being read."""
    lang = ctx.lang
    over = analysis.overview
    business = ctx.business.kind == "business"
    if business:
        from app.agent import review_business

        review_business.count(log, ctx, analysis, lambda times: _pause(pause * times))
    idle = over.get("idle")
    if idle and (idle["idle"] > 0 or not business):
        log.activity(
            "calc",
            pick(
                lang,
                f"Kartada {fmt.money(idle['idle'], lang)} bekor turibdi.",
                f"На карте без дела лежит {fmt.money(idle['idle'], lang)}.",
                f"{fmt.money(idle['idle'], lang)} sits unused on the card.",
            ),
            topic="calc",
            tool="idle.idle_balance",
            figures=[
                _figure(
                    pick(
                        lang,
                        f"Eng past qoldiq, {idle['days']} kun",
                        f"Минимальный остаток, {idle['days']} дней",
                        f"Lowest balance, {idle['days']} days",
                    ),
                    idle["min_balance"],
                    "som",
                    "min_balance",
                ),
                _figure(
                    pick(lang, "Zaxira", "Подушка", "Cushion"), idle["cushion"], "som", "cushion"
                ),
                _figure(
                    pick(lang, "Bo'sh turgan pul", "Свободные деньги", "Idle money"),
                    idle["idle"],
                    "som",
                    "idle",
                ),
            ],
        )
        _pause(pause)
    load = over.get("debt")
    if load and load.get("dsti_all") is not None and (load["payments"] > 0 or not business):
        figures = [
            _figure(
                pick(lang, "Barcha daromaddan", "От всего дохода", "Of all income"),
                load["dsti_all"],
                "share",
                "dsti_all",
            ),
            _figure(pick(lang, "Chegara", "Предел", "Limit"), load["cap"], "share", "cap"),
            _figure(
                pick(
                    lang,
                    "Yangi to'lov uchun joy",
                    "Запас на новый платёж",
                    "Room for a new payment",
                ),
                load["room_payment_confirmed"],
                "som",
                "room_payment_confirmed",
            ),
        ]
        if load.get("dsti_confirmed") is not None:
            figures.insert(
                0,
                _figure(
                    pick(
                        lang,
                        "Tasdiqlangan daromaddan",
                        "От подтверждённого дохода",
                        "Of confirmed income",
                    ),
                    load["dsti_confirmed"],
                    "share",
                    "dsti_confirmed",
                ),
            )
        log.activity(
            "calc",
            pick(
                lang,
                f"Daromadning {fmt.percent(load['dsti_all'], 0, lang)} qismi qarz to'lovlariga ketadi.",
                f"На платежи по долгам уходит {fmt.percent(load['dsti_all'], 0, lang)} дохода.",
                f"{fmt.percent(load['dsti_all'], 0, lang)} of income goes to debt payments.",
            ),
            topic="calc",
            tool="debt.load",
            figures=figures,
        )
        _pause(pause)
    score = over.get("score")
    if score:
        log.activity(
            "calc",
            pick(
                lang,
                "Bank sizni qanday ko'rishi mumkinligini chamaladim (bu mening taxminim).",
                "Прикинул, как вас может видеть банк (это моя оценка).",
                "I estimated how a bank may see you (my own estimate).",
            ),
            topic="calc",
            tool="score.estimate",
            figures=[
                _figure(
                    pick(lang, "Baho", "Оценка", "Estimate"), score["points"], "points", "points"
                )
            ],
        )
        _pause(pause)


def count(
    log: RunLog, ctx: ToolContext, analysis: Analysis, offers: list[Offer], pause: float
) -> None:
    """After the research: the deposits compared for the idle money, and the cashback."""
    lang = ctx.lang
    log.step("calc")
    # The user may have answered a question meanwhile (is this rent?): count from the ledger
    # as it stands now.
    ctx.db.expire_all()
    fresh = analyse(ctx)
    analysis.overview, analysis.txns = fresh.overview, fresh.txns
    over = analysis.overview
    business = ctx.business.kind == "business"
    idle = over.get("idle")
    ranked: list[dict] = []
    if idle and (idle["idle"] > 0 or not business):
        ranked = ranked_deposits(analysis, offers)
        if ranked:
            log.activity(
                "calc",
                pick(
                    lang,
                    f"{len(ranked)} ta omonatni shu summa uchun solishtirdim.",
                    f"Сравнил {len(ranked)} вкладов для этой суммы.",
                    f"I compared {len(ranked)} deposits for this amount.",
                ),
                topic="calc",
                tool="deposit.rank",
                figures=[
                    _figure(
                        f"{r['bank']} · {fmt.rate(r['rate'] / 100, lang)}",
                        r["yearly_interest"],
                        "som",
                    )
                    for r in ranked[:4]
                ],
            )
            _pause(pause)
    compare_investments(log, ctx, analysis, ranked, pause)
    back = over.get("cashback")
    if back:
        product = back["product"]
        log.activity(
            "calc",
            pick(
                lang,
                f"Do'kondagi xaridlaringizdan oyiga {fmt.money(back['monthly'], lang)} keshbek qaytishi mumkin.",
                f"С покупок в магазинах может возвращаться {fmt.money(back['monthly'], lang)} кешбэка в месяц.",
                f"{fmt.money(back['monthly'], lang)} of cashback a month could come back on your shopping.",
            ),
            url=product["url"],
            topic="calc",
            tool="cashback.estimate",
            figures=[
                _figure(
                    pick(
                        lang,
                        "Do'kondagi xaridlar, oyiga",
                        "Покупки в магазинах, в месяц",
                        "Shop purchases a month",
                    ),
                    back["eligible_monthly"],
                    "som",
                ),
                _figure(f"{product['bank']} · {product['name']}", product["rate"], "percent"),
                _figure(
                    pick(lang, "Qaytadi, oyiga", "Вернётся в месяц", "Comes back a month"),
                    back["monthly"],
                    "som",
                ),
            ],
        )
        _pause(pause)


def investments(log: RunLog, ctx: ToolContext, pause: float) -> None:
    """Where else money can be put, from the rules file: each option as its own page describes
    it, with no return where the page promises none."""
    for option in rules.load_investments().options:
        view = option.view(ctx.lang)
        log.activity(
            "invest",
            f"{view['name']}: {view['chip'][:1].lower()}{view['chip'][1:]}.",
            url=option.url,
            topic="offers",
            option=view,
        )
        _pause(pause * 0.6)


def compare_investments(
    log: RunLog, ctx: ToolContext, analysis: Analysis, ranked: list[dict], pause: float
) -> None:
    """A year for the idle money in each place that publishes a yearly figure, beside prices."""
    lang = ctx.lang
    book = rules.load_investments()
    amount = float((analysis.overview.get("idle") or {}).get("idle") or 0)
    figures: list[dict] = []
    if amount > 0:
        figures.append(_figure(pick(lang, "Summa", "Сумма", "Amount"), amount, "som", "amount"))
    if ranked:
        best = ranked[0]
        figures.append(_figure(best["bank"], best["rate"], "percent", "deposit.rate"))
        figures.append(_figure(best["bank"], best["yearly_interest"], "som", "deposit.year"))
    for option in book.options:
        name = pick(lang, *option.name)
        if option.rate is not None:
            figures.append(_figure(name, option.rate, "percent", f"{option.key}.rate"))
            if amount > 0:
                yearly = round(amount * option.rate / 100)
                figures.append(_figure(name, yearly, "som", f"{option.key}.year"))
        if option.price_change is not None and option.sold_back is not None:
            figures.append(_figure(name, option.price_change, "percent", f"{option.key}.price"))
            figures.append(_figure(name, option.sold_back, "percent", f"{option.key}.back"))
    inflation = pick(lang, "Inflyatsiya", "Инфляция", "Inflation")
    figures.append(_figure(inflation, book.inflation.value, "percent", "inflation.rate"))
    if amount > 0:
        lost = round(amount * book.inflation.value / 100)
        figures.append(_figure(inflation, lost, "som", "inflation.year"))
    log.activity(
        "calc",
        pick(
            lang,
            "Pul yana qayerda ishlashi mumkinligini solishtirdim.",
            "Сравнил, где ещё могут работать деньги.",
            "I compared where else the money could work.",
        ),
        url=book.inflation.url,
        topic="calc",
        tool="invest.compare",
        figures=figures,
    )
    _pause(pause)


def taxes(log: RunLog, ctx: ToolContext, analysis: Analysis, pause: float) -> None:
    """The tax rules checked against the sorted statement. They need nothing from the banks'
    pages, so this is reported before the research and shown alongside it."""
    lang = ctx.lang
    for finding in analysis.findings:
        rule = finding.get("rule")
        if not isinstance(rule, dict):
            continue
        refund = finding["kind"] == "tuition_refund"
        tax = fmt.money(finding["tax"], lang)
        log.activity(
            "tax",
            pick(
                lang,
                f"Soliqdan {tax} qaytarib olish mumkin."
                if refund
                else f"Deklaratsiya qilinmagan daromad: soliq {tax}.",
                f"Можно вернуть {tax} налога."
                if refund
                else f"Незадекларированный доход: налог {tax}.",
                f"{tax} of tax can come back."
                if refund
                else f"Income not declared yet: {tax} of tax.",
            ),
            url=rule.get("source"),
            topic="tax",
            finding={
                "kind": finding["kind"],
                "base": finding["amount_base"],
                "tax": finding["tax"],
                "due": finding.get("due"),
            },
            rule={"label": rule.get("label", ""), "source": rule.get("source", "")},
        )
        _pause(pause)


# ---------------------------------------------------------------- candidates


def _undo(lang: str) -> str:
    return pick(
        lang,
        "15 daqiqa ichida bekor qilishingiz mumkin.",
        "В течение 15 минут это можно отменить.",
        "You can undo it for 15 minutes.",
    )


def _score_figure(analysis: Analysis, lang: str) -> list[dict]:
    """How a bank may score this person (our estimate, 0-100), for a deposit or a loan card."""
    score = analysis.overview.get("score") or {}
    if score.get("points") is None:
        return []
    return [
        _figure(
            pick(
                lang,
                "Bank bahosi (taxmin)",
                "Скоринговый балл (оценка)",
                "Bank score (estimate)",
            ),
            score["points"],
            "points",
            "bank_score",
        )
    ]


def _idle_deposit(ctx: ToolContext, analysis: Analysis, offers: list[Offer]) -> list[Candidate]:
    lang = ctx.lang
    over = analysis.overview
    idle = over.get("idle") or {}
    amount = idle.get("idle") or 0
    ranked = ranked_deposits(analysis, offers)
    goal_months = int((analysis.profile.get("goal") or {}).get("months") or 0)
    if not ranked:
        return []
    best = ranked[0]
    flexible = next((r for r in ranked if r["flexible"] and r["id"] != best["id"]), None)
    guarantee = deposit_calc.guarantee(amount)
    summary = over.get("summary") or {}
    m = lambda value: fmt.money(value, lang)
    rate = fmt.rate(best["rate"] / 100, lang)
    term = best["term_months"]
    cushion_months = fmt.count(float(analysis.profile.get("cushion_months") or 1), lang)
    goal = (analysis.profile.get("goal") or {}).get("kind")

    understanding = pick(
        lang,
        f"Zaxira uchun {m(idle['cushion'])} ({cushion_months} oylik xarajat) qoldirsak, {m(amount)} kundalik hayotda kerak emas. Kartada u hech narsa ishlamaydi.",
        f"Если оставить подушку {m(idle['cushion'])} (расходы за {cushion_months} мес.), то {m(amount)} в повседневной жизни не нужны. На карте они ничего не приносят.",
        f"Keeping {m(idle['cushion'])} as a cushion ({cushion_months} month of spending), {m(amount)} is not needed day to day. On the card it earns nothing.",
    )
    if goal and goal_months:
        understanding += " " + pick(
            lang,
            f"Maqsadingizgacha {goal_months} oy bor: pul shu paytgacha bo'shashi kerak, shuning uchun uzoqroq omonatlarni hisobga olmadim.",
            f"До вашей цели {goal_months} мес.: к этому сроку деньги должны освободиться, поэтому более длинные вклады я не рассматривал.",
            f"Your goal is {goal_months} months away: the money must be free by then, so I left out longer deposits.",
        )
    if term:
        decision = pick(
            lang,
            f"Solishtirilgan {len(ranked)} ta omonatdan eng ko'p {best['bank']} «{best['name']}» beradi: {term} oyga yillik {rate}. Bu oyiga taxminan {m(best['monthly_interest'])}, yiliga {m(best['yearly_interest'])}.",
            f"Из {len(ranked)} вкладов больше всего даёт {best['bank']} «{best['name']}»: {rate} годовых на {term} мес. Это около {m(best['monthly_interest'])} в месяц, {m(best['yearly_interest'])} в год.",
            f"Of the {len(ranked)} deposits I compared, {best['bank']} “{best['name']}” pays the most: {rate} a year for {term} months. That is about {m(best['monthly_interest'])} a month, {m(best['yearly_interest'])} a year.",
        )
    else:
        decision = pick(
            lang,
            f"Solishtirilgan {len(ranked)} ta omonatdan eng ko'p {best['bank']} «{best['name']}» beradi: yillik {rate}, muddatsiz. Bu oyiga taxminan {m(best['monthly_interest'])}, yiliga {m(best['yearly_interest'])}.",
            f"Из {len(ranked)} вкладов больше всего даёт {best['bank']} «{best['name']}»: {rate} годовых, без срока. Это около {m(best['monthly_interest'])} в месяц, {m(best['yearly_interest'])} в год.",
            f"Of the {len(ranked)} deposits I compared, {best['bank']} “{best['name']}” pays the most: {rate} a year with no fixed term. That is about {m(best['monthly_interest'])} a month, {m(best['yearly_interest'])} a year.",
        )
    risks = []
    if not best["flexible"] and term:
        risk = pick(
            lang,
            f"Pul {term} oyga band bo'ladi; muddatidan oldin yopilsa, foiz kamayadi.",
            f"Деньги заняты на {term} мес.; при досрочном закрытии ставка снижается.",
            f"The money is locked for {term} months; closing early lowers the rate.",
        )
        if flexible:
            flex_rate = fmt.rate(flexible["rate"] / 100, lang)
            risk += " " + pick(
                lang,
                f"Istalgan payt olish kerak bo'lsa: {flexible['bank']} «{flexible['name']}», yillik {flex_rate}.",
                f"Если деньги могут понадобиться раньше: {flexible['bank']} «{flexible['name']}», {flex_rate} годовых.",
                f"If you may need it sooner: {flexible['bank']} “{flexible['name']}” at {flex_rate} a year, withdraw any time.",
            )
        risks.append(risk)
    risks.append(
        pick(
            lang,
            f"Omonatlar har bir bankda {m(guarantee['limit'])} gacha davlat kafolati ostida; bu summa shu chegara ichida."
            if guarantee["covered"]
            else f"Davlat kafolati har bir bankda {m(guarantee['limit'])} gacha: summaning bir qismi undan tashqarida qoladi.",
            f"Вклады гарантированы государством до {m(guarantee['limit'])} на банк; эта сумма в пределах гарантии."
            if guarantee["covered"]
            else f"Гарантия государства до {m(guarantee['limit'])} на банк: часть суммы выходит за неё.",
            f"Deposits are guaranteed by the state up to {m(guarantee['limit'])} per bank; this amount is inside it."
            if guarantee["covered"]
            else f"The state guarantee covers {m(guarantee['limit'])} per bank: part of this amount is above it.",
        )
    )
    return [
        Candidate(
            kind="idle_deposit",
            action={
                "type": "open_deposit",
                "params": {"offer_id": best["id"], "amount": amount, "from": "card"},
            },
            title=pick(
                lang,
                f"Bo'sh turgan {m(amount)}ni yillik {rate} omonatga qo'yish",
                f"Положить свободные {m(amount)} на вклад под {rate}",
                f"Put {m(amount)} of idle money into a deposit at {rate}",
            ),
            steps={
                "analysis": pick(
                    lang,
                    f"Oxirgi {idle['days']} kunda kartangizdagi qoldiq {m(idle['min_balance'])}dan pastga tushmadi. Oyiga taxminan {m(summary.get('outflow_monthly', 0))} sarflaysiz.",
                    f"За последние {idle['days']} дней остаток на карте не опускался ниже {m(idle['min_balance'])}. В месяц вы тратите около {m(summary.get('outflow_monthly', 0))}.",
                    f"For the last {idle['days']} days your card balance never went below {m(idle['min_balance'])}. You spend about {m(summary.get('outflow_monthly', 0))} a month.",
                ),
                "understanding": understanding,
                "decision": decision,
                "action": pick(
                    lang,
                    f"Ruxsatingiz bilan mashq bankida shu omonatni ochaman va kartadan {m(amount)} o'tkazaman. {_undo(lang)}",
                    f"С вашего разрешения открою этот вклад в учебном банке и переведу {m(amount)} с карты. {_undo(lang)}",
                    f"With your OK I open this deposit in the practice bank and move {m(amount)} from your card. {_undo(lang)}",
                ),
            },
            impact_monthly=best["monthly_interest"],
            impact_yearly=best["yearly_interest"],
            risks=risks,
            evidence={
                "txn_ids": [],
                "fact_ids": [],
                "offer_ids": [r["id"] for r in ranked[:3]],
                "figures": [
                    _figure(
                        pick(lang, "Bo'sh turgan pul", "Свободные деньги", "Idle money"),
                        amount,
                        "som",
                    ),
                    _figure(
                        pick(lang, "Yillik stavka", "Ставка в год", "Rate a year"),
                        best["rate"],
                        "percent",
                    ),
                    _figure(
                        pick(lang, "Yillik daromad", "Доход за год", "Interest in a year"),
                        best["yearly_interest"],
                        "som",
                    ),
                ]
                + _score_figure(analysis, lang),
            },
            facts={
                "idle": idle,
                "best": best,
                "flexible": flexible,
                "guarantee": guarantee,
                "compared": len(ranked),
            },
        )
    ]


def _overlaps(ctx: ToolContext, analysis: Analysis) -> list[Candidate]:
    """Subscriptions that cover the same thing: for each group, the costliest one to drop."""
    lang = ctx.lang
    series = analysis.series
    m = lambda value: fmt.money(value, lang)
    out: list[Candidate] = []
    proposed: set[str] = set()
    for group in analysis.overview.get("overlaps") or []:
        label = group["label"] if isinstance(group["label"], str) else pick(lang, *group["label"])
        thing = label[:1].lower() + label[1:]
        keep = next(i for i in group["items"] if i["key"] == group["keep"])
        others = [i for i in group["items"] if i["key"] != keep["key"] and i["key"] not in proposed]
        if not others:
            continue
        item = max(others, key=lambda i: (i["amount"], i["key"]))
        proposed.add(item["key"])
        yearly = item["amount"] * YEAR
        n = len(group["items"])
        listed = ", ".join(f"{i['counterparty']} ({m(i['amount'])})" for i in group["items"])
        ids = next((s.get("txn_ids") or [] for s in series if s["key"] == item["key"]), [])
        keep_ids = next((s.get("txn_ids") or [] for s in series if s["key"] == keep["key"]), [])
        out.append(
            Candidate(
                kind="subscription_overlap",
                action={
                    "type": "cancel_subscription",
                    "params": {
                        "recurring_key": item["key"],
                        "counterparty": item["counterparty"],
                        "amount": item["amount"],
                    },
                },
                title=pick(
                    lang,
                    f"{item['counterparty']} obunasini to'xtatish: {keep['counterparty']}da ham {thing} bor",
                    f"Отключить {item['counterparty']}: {thing} уже есть в {keep['counterparty']}",
                    f"Cancel {item['counterparty']}: {keep['counterparty']} already includes {thing}",
                ),
                steps={
                    "analysis": pick(
                        lang,
                        f"{label} bor {n} ta xizmatga to'laysiz: {listed}. Jami oyiga {m(group['monthly_total'])}.",
                        f"Вы платите за {n} сервиса, в которых есть {thing}: {listed}. Вместе {m(group['monthly_total'])} в месяц.",
                        f"You pay for {n} services that include {thing}: {listed}. Together {m(group['monthly_total'])} a month.",
                    ),
                    "understanding": pick(
                        lang,
                        f"{keep['counterparty']} boshqalaridan ko'proq narsani qamraydi, shuning uchun uni qoldirish ma'qul. Takrorlanayotganlar ichida eng qimmati: {item['counterparty']}.",
                        f"{keep['counterparty']} покрывает больше остальных, его стоит оставить. Самый дорогой из дублирующих: {item['counterparty']}.",
                        f"{keep['counterparty']} covers more than the others, so it is the one to keep. The costliest duplicate is {item['counterparty']}.",
                    ),
                    "decision": pick(
                        lang,
                        f"{item['counterparty']}ni to'xtatamiz. Bu oyiga {m(item['amount'])}, yiliga {m(yearly)} tejaydi.",
                        f"Отключаем {item['counterparty']}. Это экономит {m(item['amount'])} в месяц, {m(yearly)} в год.",
                        f"Stop {item['counterparty']}. That saves {m(item['amount'])} a month, {m(yearly)} a year.",
                    ),
                    "action": pick(
                        lang,
                        f"Ruxsatingiz bilan mashq bankida shu doimiy to'lovni to'xtataman. {_undo(lang)}",
                        f"С вашего разрешения остановлю этот регулярный платёж в учебном банке. {_undo(lang)}",
                        f"With your OK I stop this recurring payment in the practice bank. {_undo(lang)}",
                    ),
                },
                impact_monthly=item["amount"],
                impact_yearly=yearly,
                risks=[
                    pick(
                        lang,
                        f"Faqat {item['counterparty']}da bor narsalar (saqlangan ro'yxatlar, yuklab olinganlar) yo'qoladi.",
                        f"Пропадёт то, что есть только в {item['counterparty']} (сохранённые списки, загрузки).",
                        f"You lose what only {item['counterparty']} has (saved lists, downloads).",
                    )
                ],
                evidence={
                    "txn_ids": [*ids[-2:], *keep_ids[-1:]],
                    "fact_ids": [],
                    "offer_ids": [],
                    "figures": [
                        _figure(i["counterparty"], i["amount"], "som") for i in group["items"]
                    ],
                },
                facts={"cancel": item, "keep": keep, "group": group, "yearly": yearly},
            )
        )
    return out


def _cashback(ctx: ToolContext, analysis: Analysis) -> list[Candidate]:
    """A card that pays back a share of what is spent in shops, where the statement shows
    such spending and no cashback coming in."""
    lang = ctx.lang
    found = analysis.overview.get("cashback")
    if not found:
        return []
    m = lambda value: fmt.money(value, lang)
    product = found["product"]
    bank, name = product["bank"], product["name"]
    rate = fmt.rate(product["rate"] / 100, lang)
    eligible, monthly, yearly = found["eligible_monthly"], found["monthly"], found["yearly"]
    listed = ", ".join(f"{part['name']} ({m(part['monthly'])})" for part in found["parts"])
    # The card as an offer of this workspace, so the proposal can show its page and its date.
    offer = next(
        (o for o in known_offers(ctx, "cashback") if (o.bank, o.name) == (bank, name)), None
    )
    if offer is None:
        match = next((p for p in rules.load_cashback() if (p.bank, p.name) == (bank, name)), None)
        if match is None:
            return []
        offer = _saved_offer(ctx, match, match.as_of or date.today())
    return [
        Candidate(
            kind="cashback_card",
            action={
                "type": "order_card",
                "params": {"bank": bank, "name": name, "rate": product["rate"]},
            },
            title=pick(
                lang,
                f"Do'kondagi xaridlar uchun {rate} keshbekli karta: oyiga taxminan {m(monthly)}",
                f"Карта с кешбэком {rate} на покупки: около {m(monthly)} в месяц",
                f"A {rate} cashback card for your shopping: about {m(monthly)} a month",
            ),
            steps={
                "analysis": pick(
                    lang,
                    f"Do'kon, kafe va dorixonalarda kartangiz bilan oyiga taxminan {m(eligible)} to'laysiz: {listed}.",
                    f"В магазинах, кафе и аптеках вы платите картой около {m(eligible)} в месяц: {listed}.",
                    f"You pay about {m(eligible)} a month by card in shops, cafés and pharmacies: {listed}.",
                ),
                "understanding": pick(
                    lang,
                    f"Ko'chirmada bu xaridlardan keshbek qaytgani ko'rinmaydi. {bank} sahifasida yozilgan: «{name}» kartasi terminal orqali har bir xariddan {rate} qaytaradi.",
                    f"В выписке не видно, чтобы с этих покупок возвращался кешбэк. На странице {bank} написано: карта «{name}» возвращает {rate} с каждой покупки через терминал.",
                    f"Your statement shows no cashback coming back on them. {bank}'s page says its “{name}” card returns {rate} of every purchase made through a terminal.",
                ),
                "decision": pick(
                    lang,
                    f"Do'kondagi xaridlarni shu karta bilan to'lasangiz, oyiga taxminan {m(monthly)}, yiliga {m(yearly)} qaytadi.",
                    f"Если платить в магазинах этой картой, вернётся около {m(monthly)} в месяц, {m(yearly)} в год.",
                    f"Pay in shops with this card and about {m(monthly)} a month comes back, {m(yearly)} a year.",
                ),
                "action": pick(
                    lang,
                    f"Ruxsatingiz bilan mashq bankida shu kartaga buyurtma beraman. {_undo(lang)}",
                    f"С вашего разрешения закажу эту карту в учебном банке. {_undo(lang)}",
                    f"With your OK I order this card in the practice bank. {_undo(lang)}",
                ),
            },
            impact_monthly=monthly,
            impact_yearly=yearly,
            risks=[
                pick(
                    lang,
                    "Bank qaytariladigan summaga chegara qo'yadi va uni ballarda to'laydi; internetdagi xaridlar hisobga kirmaydi.",
                    "Банк ограничивает сумму возврата и платит её баллами; покупки в интернете не считаются.",
                    "The bank caps the amount returned and pays it in points; online purchases do not count.",
                )
            ],
            evidence={
                "txn_ids": found.get("txn_ids") or [],
                "fact_ids": [],
                "offer_ids": [offer.id],
                "figures": [
                    _figure(
                        pick(
                            lang,
                            "Do'kondagi xaridlar, oyiga",
                            "Покупки в магазинах, в месяц",
                            "Shop purchases a month",
                        ),
                        eligible,
                        "som",
                    ),
                    _figure(
                        pick(lang, "Keshbek", "Кешбэк", "Cashback"), product["rate"], "percent"
                    ),
                    _figure(
                        pick(lang, "Qaytadi, oyiga", "Вернётся в месяц", "Comes back a month"),
                        monthly,
                        "som",
                    ),
                ],
            },
            confidence="medium",
            facts={"cashback": found},
        )
    ]


def _taxes(ctx: ToolContext, analysis: Analysis) -> list[Candidate]:
    lang = ctx.lang
    m = lambda value: fmt.money(value, lang)
    out: list[Candidate] = []
    for finding in analysis.findings:
        ids = finding.get("txn_ids") or []
        rows = [t for t in analysis.txns if t.id in ids]
        year = rows[-1].date.year if rows else date.today().year
        payer = rows[-1].counterparty if rows else ""
        due = fmt.short_date(finding["due"], lang) if finding.get("due") else ""
        base, tax = finding["amount_base"], finding["tax"]
        if finding["kind"] == "rent_undeclared":
            pay_by = fmt.short_date(finding["pay_by"], lang) if finding.get("pay_by") else due
            months = finding.get("months") or len(rows)
            monthly = finding.get("monthly_base")
            analysis_text = pick(
                lang,
                f"{payer} sizga har oy {m(monthly)} yuboradi. {year}-yilda bu jami {m(base)} bo'ldi."
                if monthly
                else f"{year}-yilda ijaradan {m(base)} oldingiz.",
                f"{payer} каждый месяц присылает вам {m(monthly)}. За {year} год это {m(base)}."
                if monthly
                else f"За {year} год вы получили {m(base)} за аренду.",
                f"{payer} sends you {m(monthly)} every month. In {year} that is {m(base)} so far."
                if monthly
                else f"In {year} you received {m(base)} of rent.",
            )
            out.append(
                Candidate(
                    kind="rent_declaration",
                    action={
                        "type": "prepare_declaration",
                        "params": {"year": year, "kind": "rent", "txn_ids": ids},
                    },
                    title=pick(
                        lang,
                        f"Ijara daromadini deklaratsiya qilish: soliq {m(tax)}",
                        f"Задекларировать доход от аренды: налог {m(tax)}",
                        f"Declare your rent income: {m(tax)} of tax",
                    ),
                    steps={
                        "analysis": analysis_text,
                        "understanding": pick(
                            lang,
                            "Jismoniy shaxs olgan ijara haqi 12% soliqqa tortiladi va uni siz uchun hech kim ushlab qolmaydi. Ish haqingizdan ushlangan soliq buni qoplamaydi.",
                            "Аренда, которую получает физлицо, облагается налогом 12%, и за вас его никто не удерживает. Налог с зарплаты это не покрывает.",
                            "Rent a person receives is taxed at 12%, and nobody withholds it for you. The tax taken from your salary does not cover it.",
                        ),
                        "decision": pick(
                            lang,
                            f"{year}-yil uchun {m(base)} ijara daromadini deklaratsiya qilamiz: soliq {m(tax)}. Deklaratsiya {due} gacha, to'lov {pay_by} gacha.",
                            f"Декларируем {m(base)} аренды за {year} год: налог {m(tax)}. Декларация до {due}, оплата до {pay_by}.",
                            f"Declare {m(base)} of rent for {year}: the tax is {m(tax)}. The declaration is due by {due}, the payment by {pay_by}.",
                        ),
                        "action": pick(
                            lang,
                            "Ruxsatingiz bilan deklaratsiya uchun ma'lumotlar to'plamini tayyorlayman: sanalar, summalar, to'lovchi. Topshirishni o'zingiz my.soliq.uz orqali qilasiz.",
                            "С вашего разрешения подготовлю пакет данных для декларации: даты, суммы, плательщик. Подаёте вы сами через my.soliq.uz.",
                            "With your OK I prepare the data pack for the declaration: dates, amounts, the payer. You file it yourself at my.soliq.uz.",
                        ),
                    },
                    impact_label=pick(
                        lang,
                        f"Soliq uchun {m(tax)} ajrating",
                        f"Отложите {m(tax)} на налог",
                        f"Set {m(tax)} aside for tax",
                    ),
                    risks=[
                        pick(
                            lang,
                            f"Bu {months} oylik ko'chirma bo'yicha oldindan hisob; naqd olingan ijara bu yerda ko'rinmaydi.",
                            f"Это предварительный расчёт по выписке за {months} мес.; аренда наличными здесь не видна.",
                            f"This is an estimate from {months} months of statements; rent paid in cash is not in it.",
                        )
                    ],
                    evidence={
                        "txn_ids": ids,
                        "fact_ids": [],
                        "offer_ids": [],
                        "figures": [
                            _figure(
                                pick(lang, "Ijara daromadi", "Доход от аренды", "Rent received"),
                                base,
                                "som",
                            ),
                            _figure(pick(lang, "Soliq", "Налог", "Tax"), tax, "som"),
                        ],
                    },
                    confidence="medium",
                    facts={"finding": finding, "year": year, "payer": payer},
                )
            )
        elif finding["kind"] == "tuition_refund" and tax > 0:
            withheld = finding.get("withheld") or 0
            out.append(
                Candidate(
                    kind="tuition_refund",
                    action={
                        "type": "prepare_declaration",
                        "params": {"year": year, "kind": "tuition", "txn_ids": ids},
                    },
                    title=pick(
                        lang,
                        f"O'qish to'lovi uchun {m(tax)} soliqni qaytarib olish",
                        f"Вернуть {m(tax)} налога за оплату учёбы",
                        f"Get {m(tax)} of tax back for tuition",
                    ),
                    steps={
                        "analysis": pick(
                            lang,
                            f"{year}-yilda o'qish uchun {m(base)} to'ladingiz ({payer}).",
                            f"В {year} году вы заплатили за учёбу {m(base)} ({payer}).",
                            f"In {year} you paid {m(base)} for tuition ({payer}).",
                        ),
                        "understanding": pick(
                            lang,
                            f"O'zbekistondagi oliy ta'lim uchun to'lov daromad solig'ini kamaytiradi: to'langan summaning 12% qaytadi, lekin ish haqingizdan ushlangan soliqdan ({m(withheld)}) oshmaydi.",
                            f"Оплата вуза в Узбекистане уменьшает подоходный налог: возвращается 12% от уплаченного, но не больше налога, удержанного с зарплаты ({m(withheld)}).",
                            f"Tuition at a university in Uzbekistan lowers your income tax: 12% of what you paid comes back, up to the tax withheld from your salary ({m(withheld)}).",
                        ),
                        "decision": pick(
                            lang,
                            f"{year}-yil deklaratsiyasida {m(tax)} qaytarishni so'raymiz. Muddat: {due} gacha.",
                            f"В декларации за {year} год заявляем возврат {m(tax)}. Срок: до {due}.",
                            f"Claim {m(tax)} in your declaration for {year}, due by {due}.",
                        ),
                        "action": pick(
                            lang,
                            "Ruxsatingiz bilan to'plamni tayyorlayman: to'lovlar, qabul qiluvchi va so'raladigan summa. Topshirishni o'zingiz qilasiz.",
                            "С вашего разрешения подготовлю пакет: платежи, получатель и сумма к возврату. Подаёте вы сами.",
                            "With your OK I prepare the pack: the payments, the payee and the sum to claim. You file it yourself.",
                        ),
                    },
                    impact_yearly=tax,
                    risks=[
                        pick(
                            lang,
                            "Soliq idorasi shartnoma va to'lov hujjatlarini so'raydi.",
                            "Налоговая попросит договор и платёжные документы.",
                            "The tax office asks for the contract and the payment receipts.",
                        )
                    ],
                    evidence={
                        "txn_ids": ids,
                        "fact_ids": [],
                        "offer_ids": [],
                        "figures": [
                            _figure(
                                pick(
                                    lang,
                                    "O'qish uchun to'langan",
                                    "Оплачено за учёбу",
                                    "Paid for tuition",
                                ),
                                base,
                                "som",
                            ),
                            _figure(pick(lang, "Qaytariladi", "Вернут", "Comes back"), tax, "som"),
                        ],
                    },
                    facts={"finding": finding, "year": year, "payer": payer},
                )
            )
    return out


def _goal_loan(ctx: ToolContext, analysis: Analysis, offers: list[Offer]) -> list[Candidate]:
    """A loan for the goal, sized to both limits a bank must keep: the share of income that
    goes to payments, and the total debt against income."""
    lang = ctx.lang
    goal = analysis.profile.get("goal") or {}
    load = analysis.overview.get("debt") or {}
    room = load.get("room_payment_confirmed") or 0
    loans = sorted(
        (o for o in offers if o.kind == "loan" and o.term_months), key=lambda o: (o.rate, o.id)
    )
    if not goal.get("amount") or room <= 0 or not loans or load.get("dsti_confirmed") is None:
        return []
    best = loans[0]
    months = int(best.term_months)
    wanted = int(goal["amount"])
    by_payment = debt_calc.max_loan(room, best.rate, months)
    owed = int(load.get("owed") or 0)
    ceiling = int(load.get("dti_cap") or 0)
    by_debt = max(0, ceiling - owed) if ceiling else by_payment
    amount = min(by_payment, by_debt, wanted, best.max_amount or wanted)
    if amount <= 0:
        return []
    own = wanted - amount
    m = lambda value: fmt.money(value, lang)
    rate = fmt.rate(best.rate / 100, lang)
    share = fmt.percent(load["dsti_confirmed"], 0, lang)
    cap = fmt.percent(load["cap"], 0, lang)
    decision = pick(
        lang,
        f"{best.bank} «{best.name}»: yillik {rate}, {months} oy. Ikkala chegaraga {m(amount)} gacha kredit sig'adi.",
        f"{best.bank} «{best.name}»: {rate} годовых на {months} мес. В оба предела укладывается кредит до {m(amount)}.",
        f"{best.bank} “{best.name}”: {rate} a year for {months} months. Both limits leave room for a loan of up to {m(amount)}.",
    )
    decision += " " + (
        pick(
            lang,
            f"{m(wanted)} maqsad uchun o'zingizdan {m(own)} kerak bo'ladi.",
            f"На цель {m(wanted)} потребуется ещё {m(own)} своих.",
            f"For a goal of {m(wanted)} you would still need {m(own)} of your own.",
        )
        if own > 0
        else pick(
            lang,
            f"Bu {m(wanted)} maqsadingizni to'liq qoplaydi.",
            f"Это полностью покрывает цель {m(wanted)}.",
            f"That covers your goal of {m(wanted)} in full.",
        )
    )
    return [
        Candidate(
            kind="goal_loan",
            action={
                "type": "loan_application",
                "params": {"offer_id": best.id, "amount": amount, "months": months},
            },
            title=pick(
                lang,
                f"Maqsad uchun kredit: sizga {m(amount)} gacha sig'adi",
                f"Кредит на цель: вам по силам до {m(amount)}",
                f"A loan for your goal: up to {m(amount)} fits",
            ),
            steps={
                "analysis": pick(
                    lang,
                    f"Kredit va muddatli to'lovlaringiz oyiga {m(load['payments'])}: bu tasdiqlangan daromadingizning {share} qismi. Jami qarzingiz {m(owed)}.",
                    f"Ваши платежи по кредитам и рассрочкам {m(load['payments'])} в месяц: это {share} подтверждённого дохода. Всего вы должны {m(owed)}.",
                    f"Your loan and instalment payments are {m(load['payments'])} a month: {share} of your confirmed income. In total you owe {m(owed)}.",
                ),
                "understanding": pick(
                    lang,
                    f"Markaziy bankning ikki chegarasi bor. To'lovlar daromadning {cap} qismidan oshmasligi kerak: sizda oyiga yana {m(room)} uchun joy bor. Jami qarz esa daromadingizga ko'ra {m(ceiling)} dan oshmasligi kerak.",
                    f"У Центрального банка два предела. Платежи не должны превышать {cap} дохода: у вас запас ещё на {m(room)} в месяц. А общий долг при вашем доходе не должен превышать {m(ceiling)}.",
                    f"The Central Bank sets two limits. Payments may not pass {cap} of income: you have room for {m(room)} more a month. And total debt may not pass {m(ceiling)} for your income.",
                ),
                "decision": decision,
                "action": pick(
                    lang,
                    "Men faqat ariza qoralamasini tayyorlay olaman; uni bankka hech qachon o'zim yubormayman.",
                    "Я могу только подготовить черновик заявки; в банк я её никогда не отправляю сам.",
                    "I can only draft the application for you to read; I never send it to a bank.",
                ),
            },
            impact_label=pick(lang, f"{m(amount)} gacha", f"до {m(amount)}", f"up to {m(amount)}"),
            risks=[
                pick(
                    lang,
                    "Yangi kredit har oy jamg'arishingiz mumkin bo'lgan pulni kamaytiradi; kechikkan to'lov kredit tarixini buzadi.",
                    "Новый кредит уменьшает то, что вы можете откладывать каждый месяц; просрочка портит кредитную историю.",
                    "A new loan lowers what you can save each month; a late payment damages your credit history.",
                )
            ],
            evidence={
                "txn_ids": [],
                "fact_ids": [],
                "offer_ids": [best.id],
                "figures": [
                    _figure(
                        pick(lang, "Oylik to'lovlar", "Платежи в месяц", "Payments a month"),
                        load["payments"],
                        "som",
                    ),
                    _figure(
                        pick(
                            lang,
                            "Yangi to'lov uchun joy",
                            "Запас на новый платёж",
                            "Room for a new payment",
                        ),
                        room,
                        "som",
                    ),
                    _figure(
                        pick(lang, "Sig'adigan kredit", "Посильный кредит", "Loan that fits"),
                        amount,
                        "som",
                    ),
                ]
                + _score_figure(analysis, lang),
            },
            confidence="medium",
            facts={
                "goal": goal,
                "debt": load,
                "offer": offer_fact(best),
                "amount": amount,
                "own": own,
                "months": months,
            },
        )
    ]


def candidates(ctx: ToolContext, analysis: Analysis, offers: list[Offer]) -> list[Candidate]:
    """Everything worth proposing for this workspace, the most valuable first."""
    found: list[Candidate] = []
    if ctx.business.kind == "business":
        from app.agent import review_business

        found += review_business.candidates(ctx, analysis, offers)
    else:
        found += _idle_deposit(ctx, analysis, offers)
        found += _overlaps(ctx, analysis)
        found += _cashback(ctx, analysis)
        found += _taxes(ctx, analysis)
        found += _goal_loan(ctx, analysis, offers)
    return found


# ---------------------------------------------------------------- every language

LANGS = ("uz", "ru", "en")
log_ = logging.getLogger(__name__)


def _said(item: Candidate) -> dict:
    figures = (item.evidence or {}).get("figures") or []
    return {
        "title": item.title,
        "steps": dict(item.steps),
        "impact_label": item.impact_label,
        "risks": list(item.risks),
        "figures": [str(f.get("label") or "") for f in figures if isinstance(f, dict)],
    }


def in_every_language(
    ctx: ToolContext, found: list[Candidate], offers: list[Offer], wording=None
) -> list[dict]:
    """For each finding, its words in the languages the review is not being made in.

    The findings come from the calculators, so the same finding is worded again from the same
    figures: nothing is translated and nothing is looked up twice. `wording(ctx, findings)`
    may then give them recorded words (a recorded review has them in each language). The
    screen can change language afterwards without the review being made again.
    """
    from app.agent.review_replay import _match

    out: list[dict] = [{} for _ in found]
    keys = [(item.kind, _match(ctx.db, item.action)) for item in found]
    for lang in LANGS:
        if lang == ctx.lang:
            continue
        try:
            other = replace(ctx, lang=lang)
            theirs = candidates(other, analyse(other), offers)
            if wording is not None:
                wording(other, theirs)
            by_key = {(c.kind, _match(ctx.db, c.action)): c for c in theirs}
        except Exception:
            log_.exception("could not word the findings in %s", lang)
            continue
        # The calculators list the same findings in the same order in any language; when a
        # list differs, a finding is found by what it does.
        aligned = [c.kind for c in theirs] == [c.kind for c in found]
        for index, key in enumerate(keys):
            match = theirs[index] if aligned else by_key.get(key)
            if match is not None:
                out[index][lang] = _said(match)
    return out


# ---------------------------------------------------------------- propose


def propose(
    log: RunLog,
    ctx: ToolContext,
    found: list[Candidate],
    pause: float,
    author: str = "rules",
    words: list[dict] | None = None,
) -> int:
    """Save each candidate as a proposal and show it landing. Returns how many were made.
    `words[i]` is finding i in the other languages (see `in_every_language`)."""
    lang = ctx.lang
    log.step("propose")
    made = 0
    for index, item in enumerate(found):
        try:
            proposal = proposals.create(
                ctx.db,
                ctx.business,
                run_id=ctx.run_id,
                kind=item.kind,
                lang=lang,
                title=item.title,
                steps=item.steps,
                impact_monthly=item.impact_monthly,
                impact_yearly=item.impact_yearly,
                impact_label=item.impact_label,
                risks=item.risks,
                evidence=item.evidence,
                action=item.action,
                confidence=item.confidence,
                author=item.author if author == "rules" else author,
                words=words[index] if words and index < len(words) else None,
            )
        except ActionError as error:
            ctx.db.rollback()
            log.activity("note", error.text(lang))
            continue
        ctx.db.commit()
        made += 1
        log.activity("propose", item.title, topic="proposals", proposal_id=proposal.id)
        _pause(pause)
        if proposal.tier == "auto" and proposal.status == "proposed":
            _carry_out(log, ctx, proposal)
            _pause(pause)
    return made


def _carry_out(log: RunLog, ctx: ToolContext, proposal) -> None:
    """The user's own rule lets this one through: do it now, and say so."""
    lang = ctx.lang
    try:
        entry = actions.execute(
            ctx.db,
            ctx.business,
            proposal,
            proposal.action,
            "mandate",
            proposals.snapshot(proposal),
            lang,
        )
    except ActionError as error:
        ctx.db.rollback()
        log.activity("note", error.text(lang), topic="proposals", proposal_id=proposal.id)
        return
    if entry.status == "done":
        log.activity(
            "note",
            pick(
                lang,
                "Qoidangiz bunga ruxsat beradi, shuning uchun o'zim bajardim. Bekor qilish mumkin.",
                "Ваше правило это разрешает, поэтому я сделал это сам. Можно отменить.",
                "Your rule allows this one, so I did it myself. You can undo it.",
            ),
            topic="proposals",
            proposal_id=proposal.id,
            action_id=entry.id,
        )


def closing(lang: str, made: int) -> str:
    if not made:
        return pick(
            lang,
            "Hozircha taklif qiladigan narsa topmadim.",
            "Пока не нашёл, что предложить.",
            "I found nothing to propose for now.",
        )
    return pick(
        lang,
        f"{made} ta taklif tayyor. Hal qilish sizdan.",
        f"Готово предложений: {made}. Решать вам.",
        f"{made} proposals are ready. The decision is yours.",
    )


def run_review(log: RunLog, ctx: ToolContext) -> None:
    pause = _step_seconds()
    analysis = analyse(ctx)
    scan(log, ctx, analysis, pause)
    sort(log, ctx, analysis, pause)
    first_figures(log, ctx, analysis, pause)
    taxes(log, ctx, analysis, pause)
    offers = offers_from_file(log, ctx, pause)
    investments(log, ctx, pause)
    count(log, ctx, analysis, offers, pause)
    found = candidates(ctx, analysis, offers)
    made = propose(log, ctx, found, pause, words=in_every_language(ctx, found, offers))
    log.finish("done", closing(ctx.lang, made))
