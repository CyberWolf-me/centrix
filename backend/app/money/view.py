"""Everything the workspace screen shows, computed from the ledger with the calculators.

Nothing here is stored: `overview` reads the rows and works the figures out each time. "Today" is
the date of the last row that came from the user (a statement, a voice or manual entry), never
the clock, so a statement that ends on 20 November reads the same on any day.

One reading of the contract is made here and nowhere else: the cushion kept on the card is
`cushion_months` of the FIXED monthly payments (the monthly series going out: loans, instalment
plans, utilities, subscriptions, support). Day-to-day spending is already inside the lowest
balance of the window, which is the balance after a whole month of it.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Business, InputSet
from app.lang import pick
from app.money.calc import (
    cashback,
    cashflow,
    debt,
    health,
    idle,
    recurring,
    score,
    spending,
    tax_business,
    tax_personal,
)
from app.money.models import BankAccount, BankCancelled, BankRule, Obligation, Txn
from app.money.rules import figure, load_cashback, load_categories, load_merchants, need

WINDOW_DAYS = 60
DEBT_KINDS = ("loan", "instalment")

_KINDS = {
    "subscription": ("Obuna", "Подписка", "Subscription"),
    "utility": ("Kommunal va aloqa", "Коммунальные и связь", "Utilities and telecom"),
    "loan": ("Kredit", "Кредит", "Loan"),
    "instalment": ("Muddatli to'lov", "Рассрочка", "Instalment plan"),
    "income": ("Daromad", "Доход", "Income"),
    "rent": ("Ijara", "Аренда", "Rent"),
    "transfer": ("O'tkazma", "Перевод", "Transfer"),
}
_HEALTH = {
    "savings_rate": ("Jamg'arish ulushi", "Доля сбережений", "Savings rate"),
    "cushion": ("Zaxira (oylar)", "Запас (месяцев)", "Cushion (months)"),
    "debt_load": ("Qarz yuki", "Долговая нагрузка", "Debt load"),
    "subscriptions": ("Obunalar ulushi", "Доля подписок", "Subscriptions share"),
    "idle": ("Ishlamayotgan pul", "Неработающие деньги", "Idle money"),
}
_SCORE = {
    "debt_load": ("Qarz yuki", "Долговая нагрузка", "Debt load"),
    "on_time": ("To'lovlar o'z vaqtida", "Платежи вовремя", "Payments on time"),
    "income_history": ("Daromad tarixi (oylar)", "История дохода (месяцев)", "Income history"),
    "income_confirmed": ("Tasdiqlangan daromad", "Подтверждённый доход", "Confirmed income"),
    "cushion": ("Zaxira (oylar)", "Запас (месяцев)", "Cushion (months)"),
}
_BANDS = {
    "strong": ("Kuchli", "Сильная", "Strong"),
    "fair": ("O'rtacha", "Средняя", "Fair"),
    "weak": ("Zaif", "Слабая", "Weak"),
}
_SCORE_NOTE = (
    "Bu bizning bahomiz, kredit byurosining balli emas.",
    "Это наша оценка, а не балл кредитного бюро.",
    "This is our own estimate, not the credit bureau's score.",
)
_FINDINGS = {
    "rent_undeclared": (
        "Ijara daromadi: deklaratsiya va 12% soliq",
        "Доход от аренды: декларация и налог 12%",
        "Rent received: a declaration and 12% tax",
    ),
    "tuition_refund": (
        "Kontrakt to'lovidan soliqni qaytarish",
        "Возврат налога за оплату контракта",
        "Tax back for the tuition paid",
    ),
    "foreign_income": (
        "Chet eldan daromad: deklaratsiya",
        "Доход из-за рубежа: декларация",
        "Income from abroad: a declaration",
    ),
}
_TAX_LINES = {
    "turnover_tax": ("Aylanmadan soliq", "Налог с оборота", "Turnover tax"),
    "social_tax_own": (
        "Ijtimoiy soliq (o'zi uchun)",
        "Социальный налог (за себя)",
        "Social tax (own)",
    ),
    "social_tax_staff": (
        "Ijtimoiy soliq (xodimlar uchun)",
        "Социальный налог (за работников)",
        "Social tax (staff)",
    ),
    "social_tax_payroll": (
        "Ijtimoiy soliq (ish haqi fondidan)",
        "Социальный налог (с фонда оплаты труда)",
        "Social tax (on payroll)",
    ),
    "social_tax_voluntary": (
        "Ijtimoiy soliq (ixtiyoriy)",
        "Социальный налог (добровольно)",
        "Social tax (voluntary)",
    ),
}
_REGIMES = {
    "self_employed": ("O'zini o'zi band qilgan", "Самозанятый", "Self-employed"),
    "yatt": ("Yakka tartibdagi tadbirkor (YaTT)", "Индивидуальный предприниматель", "Sole trader"),
    "llc": ("MChJ", "ООО", "Company (LLC)"),
}
_DAILY = ("Kundalik xarajatlar", "Повседневные расходы", "Day-to-day spending")


# ---------------------------------------------------------------- reading


def _ledger(db: Session, business_id: str) -> list[Txn]:
    """The user's own rows; lines the practice bank wrote (own transfers) are left out."""
    return list(
        db.scalars(
            select(Txn)
            .where(Txn.business_id == business_id, Txn.source != "bank")
            .order_by(Txn.date, Txn.id)
        )
    )


def _profile(db: Session, business_id: str) -> dict:
    latest = db.scalars(
        select(InputSet)
        .where(InputSet.business_id == business_id)
        .order_by(InputSet.version.desc())
        .limit(1)
    ).first()
    return dict(latest.data) if latest else {}


def _rule(key: str, lang: str) -> dict:
    return {"key": key, **figure(key).view(lang)}


def categories(kind: str, lang: str) -> list[dict]:
    """The categories a workspace of this kind uses, named in `lang`."""
    rules = load_categories()
    allowed = set(rules.ids(kind))
    return [
        {"id": c.id, "name": pick(lang, *c.name), "icon": c.icon}
        for c in rules.categories
        if c.id in allowed
    ]


def txn_view(txn: Txn) -> dict:
    return {
        "id": txn.id,
        "date": txn.date.isoformat(),
        "amount": txn.amount,
        "direction": txn.direction,
        "counterparty": txn.counterparty,
        "note": txn.note,
        "channel": txn.channel,
        "source": txn.source,
        "account": txn.account,
        "category": txn.category,
        "lane": txn.lane,
        "tax_class": txn.tax_class,
        "recurring_key": txn.recurring_key,
        "confidence": txn.confidence,
        "needs_review": txn.needs_review,
        "balance_after": txn.balance_after,
    }


def transactions(
    db: Session,
    business_id: str,
    limit: int = 50,
    offset: int = 0,
    category: str | None = None,
    q: str | None = None,
) -> dict:
    """The ledger, newest first: `{total, items}`. `q` searches counterparty and note."""
    query = select(Txn).where(Txn.business_id == business_id)
    if category:
        query = query.where(Txn.category == category)
    found = list(db.scalars(query.order_by(Txn.date.desc(), Txn.id.desc())))
    if q:
        needle = q.casefold()  # in Python: SQLite's LIKE ignores case only for ASCII
        found = [t for t in found if needle in f"{t.counterparty} {t.note}".casefold()]
    return {
        "total": len(found),
        "limit": limit,
        "offset": offset,
        "items": [txn_view(t) for t in found[offset : offset + limit]],
    }


# ---------------------------------------------------------------- parts


def _obligations(db: Session, business_id: str, as_of: date | None) -> list[dict]:
    rows = db.scalars(
        select(Obligation).where(Obligation.business_id == business_id).order_by(Obligation.id)
    )
    return [
        {
            "id": o.id,
            "kind": o.kind,
            "counterparty": o.counterparty,
            "amount": o.amount,
            "monthly": o.monthly,
            "due": o.due.isoformat() if o.due else None,
            "months_left": o.months_left,
            "status": o.status,
            "note": o.note,
            "overdue_days": (as_of - o.due).days
            if as_of and o.due and o.status == "open" and o.due < as_of
            else 0,
        }
        for o in rows
    ]


def _on_time_share(series: list[dict], as_of: date) -> float:
    """Share of the expected loan and instalment payments that were made."""
    made = expected = 0
    for item in series:
        if item["kind"] in DEBT_KINDS and item["direction"] == "out":
            late = as_of > date.fromisoformat(item["next_date"]) + timedelta(days=5)
            made += item["times"]
            expected += item["times"] + (1 if late else 0)
    return made / expected if expected else 1.0


def _tax_personal(rows: list[Txn], series: list[dict], as_of: date, lang: str) -> dict:
    findings = tax_personal.duties(rows, series, as_of.year)
    for finding in findings:
        finding["title"] = pick(lang, *_FINDINGS[finding["kind"]])
        finding["rule"] = _rule(finding["rule"], lang)
    salaries = [t for t in rows if t.direction == "in" and t.category == "salary"]
    withheld = sum(tax_personal.salary_tax_withheld(t.amount)["tax"] for t in salaries)
    return {
        "kind": "personal",
        "year": as_of.year,
        "findings": findings,
        "salary_withheld": {
            "months": len(salaries),
            "net": sum(t.amount for t in salaries),
            "tax": withheld,
            "rule": _rule("pit_rate", lang),
        },
    }


def _tax_business(rows: list[Txn], profile: dict, totals: dict, lang: str) -> dict:
    regime = profile.get("regime") if profile.get("regime") in tax_business.REGIMES else "yatt"
    staff = int(profile.get("staff") or 0)
    pack = tax_business.report_pack(rows)
    receipts = pack["totals"]["business_income"]
    # The 1% rate is the reading of the 2026 rules we could not confirm at the source: it is
    # used here and carries `verified: False`, so the screen labels it.
    turnover = tax_business.turnover(receipts, regime, allow_unverified=True)
    sales = [t for t in rows if t.direction == "in" and t.tax_class == "business_income"]
    receipts_monthly = spending.summary(sales)["income_monthly"]
    monthly = tax_business.turnover(receipts_monthly, regime, allow_unverified=True)
    brv = int(need("brv"))
    compare = tax_business.compare(
        receipts_monthly * 12, totals["outflow_business_monthly"] * 12, staff, allow_unverified=True
    )
    for row in compare:
        row["label"] = pick(lang, *_REGIMES[row["regime"]])
        for line in row["lines"]:
            line["label"] = pick(lang, *_TAX_LINES[line["key"]])
    turnover_rule = (
        _rule("turnover_tax_small", lang) if regime != "llc" else {"key": None, "verified": True}
    )
    return {
        "kind": "business",
        "regime": regime,
        "regime_label": pick(lang, *_REGIMES[regime]),
        "period": pack["period"],
        "turnover": {**turnover, "rule": turnover_rule},
        "turnover_monthly": {"base": receipts_monthly, "tax": monthly["tax"]},
        "social_monthly": {
            "amount": tax_business.social(regime, brv, 1, allow_unverified=True),
            "rule": _rule("yatt_social_tax", lang) if regime == "yatt" else None,
        },
        # A year at the monthly averages of the statement: a projection, labelled as one.
        "compare": {"basis": "monthly_average_x12", "rows": compare},
        "pack": pack,
    }


def _cashflow(card_rows: list[Txn], series: list[dict], obligations, balance, as_of, lang) -> dict:
    in_series = {txn_id for item in series for txn_id in item["txn_ids"]}
    start = as_of - timedelta(days=WINDOW_DAYS - 1)
    loose = [t for t in card_rows if t.date >= start and t.id not in in_series]
    days = max(1, min(WINDOW_DAYS, (as_of - card_rows[0].date).days + 1)) if card_rows else 1
    daily_in = round(sum(t.amount for t in loose if t.direction == "in") / days)
    daily_out = round(sum(t.amount for t in loose if t.direction == "out") / days)
    result = cashflow.forecast(balance, series, obligations, daily_in, daily_out, 30, as_of)
    for gap in result["gaps"]:
        if gap["cause"] == "daily":
            gap["cause"] = pick(lang, *_DAILY)
    result["avg_daily_in"], result["avg_daily_out"] = daily_in, daily_out
    result["start_balance"] = balance
    return result


# ---------------------------------------------------------------- the whole view


def _cashback(db: Session, business: Business, rows: list[Txn], names, lang: str) -> dict | None:
    """What the best published cashback card would return on the card's shop purchases; None
    when there is nothing to gain (no such spending, cashback already coming in, or the card
    already ordered in the practice bank)."""
    products = [p for p in load_cashback() if p.verified]
    if not products or cashback.already_paid(rows):
        return None
    ordered = db.scalars(
        select(BankRule).where(
            BankRule.business_id == business.id,
            BankRule.kind == "cashback",
            BankRule.active.is_(True),
        )
    ).first()
    if ordered is not None:
        return None
    product = max(products, key=lambda p: p.rate)
    paid = [t for t in rows if t.direction == "out" and t.channel == "card"]
    found = cashback.estimate(spending.summary(paid)["by_category"], product.rate)
    if found["monthly"] <= 0:
        return None
    for part in found["parts"]:
        part["name"] = pick(lang, *(names.get(part["category"]) or names["other"]).name)
    found["txn_ids"] = [t.id for t in paid if t.category in cashback.IN_STORE][-3:]
    found["product"] = {
        "bank": product.bank,
        "name": product.name,
        "rate": product.rate,
        "url": product.url,
        "as_of": product.as_of.isoformat() if product.as_of else None,
        "quote": product.quote,
    }
    return found


def stated_salary(profile: dict) -> int:
    """The monthly salary the person gave when they started (0 when they gave none)."""
    value = profile.get("salary")
    if isinstance(value, bool) or not isinstance(value, int | float):
        return 0
    return max(0, int(value))


def _month(rows: list[Txn], salary: int, income_monthly: int, day: date, names, lang: str) -> dict:
    """This month against the salary: spent so far, what is left, and per day until the month ends.

    The month is the one of `day` (the last day with rows, or today). Spending is money out less
    refunds; income is the stated salary, or what the statement shows when none was stated."""
    start = day.replace(day=1)
    last = calendar.monthrange(day.year, day.month)[1]
    inside = [t for t in rows if start <= t.date <= day]
    out = [t for t in inside if t.direction == "out"]
    refunds = sum(t.amount for t in inside if t.direction == "in" and t.category == "refund")
    spent = max(0, sum(t.amount for t in out) - refunds)
    earned = sum(t.amount for t in inside if spending.earned(t))
    income = salary or income_monthly
    groups: dict[str, int] = {}
    for t in out:
        groups[t.category] = groups.get(t.category, 0) + t.amount
    table = []
    for category, total in sorted(groups.items(), key=lambda item: (-item[1], item[0])):
        rule = names.get(category) or names["other"]
        table.append(
            {
                "category": category,
                "name": pick(lang, *rule.name),
                "icon": rule.icon,
                "total": total,
                "share": round(total / spent, 3) if spent else 0.0,
            }
        )
    days_left = last - day.day + 1
    left = income - spent

    def spent_on(first: date, final: date) -> int:
        span = [t for t in rows if first <= t.date <= final]
        gone = sum(t.amount for t in span if t.direction == "out")
        back = sum(t.amount for t in span if t.direction == "in" and t.category == "refund")
        return max(0, gone - back)

    # Each day of the month so far, for the bar chart.
    daily = [
        {"day": d.isoformat(), "spent": spent_on(d, d)}
        for d in (start + timedelta(days=n) for n in range(day.day))
    ]
    # The same days of last month, to say "x% less than last month"; None without its rows.
    before_end = start - timedelta(days=1)
    before_start = before_end.replace(day=1)
    same_day = before_start.replace(day=min(day.day, before_end.day))
    had_before = any(before_start <= t.date <= before_end for t in rows)
    before = spent_on(before_start, same_day) if had_before else None
    return {
        "month": start.isoformat()[:7],
        "day": day.isoformat(),
        "days": last,
        "days_left": days_left,
        "income": income,
        "income_source": "stated" if salary else "statement",
        "earned": earned,
        "spent": spent,
        "left": left,
        "per_day": max(0, left) // days_left if days_left else 0,
        # Where spending should be by today if it were spread evenly over the month.
        "pace": income * day.day // last,
        "by_category": table,
        "count": len(out),
        "daily": daily,
        "before": before,
    }


def overview(db: Session, business: Business, lang: str) -> dict:
    """`{profile, months, summary, recurring, overlaps, idle, debt, score, health, tax,
    cashflow (business only), obligations}` plus `as_of` and `categories`."""
    kind = "business" if business.kind == "business" else "personal"
    profile = _profile(db, business.id)
    rows = _ledger(db, business.id)
    as_of = max((t.date for t in rows), default=None)
    names = load_categories().by_id()

    def named(table: list[dict]) -> list[dict]:
        for row in table:
            rule = names.get(row["category"]) or names["other"]
            row["name"], row["icon"] = pick(lang, *rule.name), rule.icon
        return table

    # -- spending
    totals = spending.summary(rows)
    named(totals["by_category"])
    named(totals["income_by_category"])
    months = totals.pop("months")
    # A person's income is the salary they stated, when they did: a statement mixes it with
    # transfers between their own cards, which are not income.
    salary = stated_salary(profile) if kind == "personal" else 0
    totals["income_source"] = "stated" if salary else "statement"
    if salary:
        totals["income_monthly"] = salary
        totals["savings_rate"] = round((salary - totals["outflow_monthly"]) / salary, 3)
        for row in months:
            row["income"] = salary
            row["net"] = salary - row["outflow"]
    business_out = [t for t in rows if t.direction == "out" and t.lane == "business"]
    totals["outflow_business_monthly"] = spending.summary(
        [t for t in rows if t.direction == "in"] + business_out
    )["outflow_monthly"]
    totals["rows"] = len(rows)
    totals["needs_review"] = sum(1 for t in rows if t.needs_review)
    totals["sorted_share"] = round(1 - totals["needs_review"] / len(rows), 3) if rows else 0.0

    # -- monthly series, and the ones stopped in the practice bank
    stopped = set(
        db.scalars(
            select(BankCancelled.recurring_key).where(BankCancelled.business_id == business.id)
        )
    )
    series = recurring.detect(rows)
    for item in series:
        item["kind_label"] = pick(lang, *_KINDS[item["kind"]])
        item["cancelled"] = item["key"] in stopped
    live = [item for item in series if not item["cancelled"]]
    overlaps = recurring.overlaps(live, load_merchants())
    for group in overlaps:
        group["label"] = pick(lang, *group["label"])
    committed = sum(item["amount"] for item in live if item["direction"] == "out")
    subscriptions = sum(item["amount"] for item in live if item["kind"] == "subscription")

    # -- the card: what the statement shows, and what the practice bank has moved since
    card_rows = [t for t in rows if t.account == "card"]
    with_balance = [t for t in card_rows if t.balance_after is not None]
    statement_closing = with_balance[-1].balance_after if with_balance else 0
    card = db.scalars(
        select(BankAccount)
        .where(
            BankAccount.business_id == business.id,
            BankAccount.kind == "card",
            BankAccount.status == "open",
        )
        .order_by(BankAccount.id)
        .limit(1)
    ).first()
    balance = card.balance if card else statement_closing
    moved_out = max(0, statement_closing - balance)  # already put aside: no longer idle
    cushion_months = float(profile.get("cushion_months") or 1.0)
    idle_now = idle.idle_balance(
        [(day, low - moved_out) for day, low in idle.daily_balances(card_rows)],
        committed,
        cushion_months,
        WINDOW_DAYS,
    )
    idle_now.update(
        {
            "balance": balance,
            "cushion_months": cushion_months,
            "cushion_basis": "fixed_monthly_payments",
            "committed_monthly": committed,
        }
    )

    # -- debts and how a lender would see them
    obligations = _obligations(db, business.id, as_of)
    payments = sum(i["amount"] for i in live if i["kind"] in DEBT_KINDS and i["direction"] == "out")
    if not payments:
        payments = sum(
            o["monthly"] or 0
            for o in obligations
            if o["status"] == "open" and o["kind"] in DEBT_KINDS
        )
    incoming = [item for item in live if item["direction"] == "in"]
    income_confirmed = sum(i["amount"] for i in incoming if i["category"] == "salary")
    income_other = sum(i["amount"] for i in incoming if i["category"] != "salary")
    if kind == "business" or not incoming:
        income_confirmed, income_other = 0, totals["income_monthly"]
    if salary:
        income_confirmed, income_other = salary, 0
    load = debt.load(income_confirmed, income_other, payments)
    confirmed = income_confirmed > 0
    load.update(
        {
            "income_confirmed": income_confirmed,
            "income_other": income_other,
            "dti_cap": debt.dti_cap(income_confirmed if confirmed else income_other, confirmed),
            "owed": sum(
                o["amount"]
                for o in obligations
                if o["status"] == "open" and o["kind"] in (*DEBT_KINDS, "borrowed", "payable")
            ),
            "rule": _rule("dsti_cap", lang),
        }
    )
    dsti = load["dsti_confirmed"] if confirmed else load["dsti_all"]
    income_all = income_confirmed + income_other
    outflow = totals["outflow_monthly"]
    held_months = balance / outflow if outflow else 0.0

    estimate = score.estimate(
        dsti,
        _on_time_share(live, as_of) if as_of else 1.0,
        max((i["times"] for i in incoming), default=totals["full_months"]),
        income_confirmed / income_all if income_all else 0.0,
        held_months,
    )
    estimate["band_label"] = pick(lang, *_BANDS[estimate["band"]])
    estimate["note"] = pick(lang, *_SCORE_NOTE)
    for factor in estimate["factors"]:
        factor["label"] = pick(lang, *_SCORE[factor["key"]])

    wellbeing = health.score(
        totals["savings_rate"],
        held_months,
        dsti,
        subscriptions / outflow if outflow else 0.0,
        idle_now["idle"] / balance if balance > 0 else 0.0,
    )
    for part in wellbeing["parts"]:
        part["label"] = pick(lang, *_HEALTH[part["key"]])

    out = {
        "as_of": as_of.isoformat() if as_of else None,
        "profile": profile,
        "categories": categories(kind, lang),
        "months": months,
        "summary": totals,
        "recurring": series,
        "overlaps": overlaps,
        "idle": idle_now,
        "debt": load,
        "score": estimate,
        "health": wellbeing,
        "obligations": obligations,
    }
    if kind == "personal":
        out["cashback"] = _cashback(db, business, rows, names, lang)
        out["month"] = _month(
            rows, salary, totals["income_monthly"], as_of or date.today(), names, lang
        )
    if not rows:
        out["tax"] = {"kind": kind, "findings": []}
    elif kind == "business":
        out["tax"] = _tax_business(rows, profile, totals, lang)
    else:
        out["tax"] = _tax_personal(rows, live, as_of, lang)
    if kind == "business":
        out["cashflow"] = (
            _cashflow(card_rows, live, obligations, balance, as_of, lang)
            if rows
            else {"days": [], "gaps": []}
        )
    return out
