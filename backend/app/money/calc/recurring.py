"""Payments that come back every month, and subscriptions that cover the same thing.

A series is at least 2 payments to the same counterparty, in the same direction, 25-35 days apart,
with amounts within 10% of the smallest one. Two more conditions keep day-to-day spending out:
payments closer than 25 days rule the group of amounts out, and the series must be at least half
of all the payments to that counterparty (a shop visited twenty times is not a subscription).
"""

from __future__ import annotations

import re
from collections import defaultdict
from itertools import pairwise

from app.money.calc.base import Tx, add_months, rows
from app.money.rules import MerchantRules, plain

MIN_GAP, MAX_GAP = 25, 35
TOLERANCE = 0.10

_OUT_KINDS = {
    "subscriptions": "subscription",
    "utilities": "utility",
    "mobile_internet": "utility",
    "loans": "loan",
    "instalments": "instalment",
    "housing": "rent",
    "rent_paid": "rent",
}
_IN_KINDS = {"rent_income": "rent", "transfer_in": "transfer"}


def series_key(direction: str, counterparty: str) -> str:
    """The stable name of a series: direction and the plain counterparty."""
    return f"{direction}:{plain(counterparty).replace(' ', '-')}"[:80]


def _kind(direction: str, category: str) -> str:
    if direction == "in":
        return _IN_KINDS.get(category, "income")
    return _OUT_KINDS.get(category, "transfer")


def _amount_groups(items: list[Tx]) -> list[list[Tx]]:
    """Payments grouped so that each amount is within 10% of the smallest in its group."""
    groups: list[list[Tx]] = []
    for t in sorted(items, key=lambda t: t.amount):
        if groups and t.amount <= groups[-1][0].amount * (1 + TOLERANCE):
            groups[-1].append(t)
        else:
            groups.append([t])
    return groups


def _monthly_run(items: list[Tx]) -> list[Tx]:
    """The latest run of payments 25-35 days apart; empty if any two are closer than 25 days."""
    ordered = sorted(items, key=lambda t: t.date)
    run = [ordered[0]]
    for previous, current in pairwise(ordered):
        gap = (current.date - previous.date).days
        if gap < MIN_GAP:
            return []
        run = run + [current] if gap <= MAX_GAP else [current]
    return run


def detect(txns) -> list[dict]:
    """Every monthly series in the ledger, incoming first, then by amount."""
    by_party: dict[tuple[str, str], list[Tx]] = defaultdict(list)
    for t in rows(txns):
        if plain(t.counterparty):
            by_party[(t.direction, plain(t.counterparty))].append(t)

    found = []
    for (direction, _), items in by_party.items():
        for group in _amount_groups(items):
            run = _monthly_run(group)
            if len(run) < 2 or len(run) * 2 < len(items):
                continue
            last = run[-1]
            found.append(
                {
                    "key": series_key(direction, last.counterparty),
                    "counterparty": last.counterparty,
                    "direction": direction,
                    "amount": last.amount,
                    "cadence": "monthly",
                    "times": len(run),
                    "last_date": last.date.isoformat(),
                    "next_date": add_months(last.date, 1).isoformat(),
                    "kind": _kind(direction, last.category),
                    "category": last.category,
                    "txn_ids": [t.id for t in run if t.id is not None],
                }
            )
    # Two series with one counterparty (two plans at one shop) need different keys.
    seen: dict[str, int] = defaultdict(int)
    for item in sorted(found, key=lambda s: (s["key"], s["amount"])):
        seen[item["key"]] += 1
        if seen[item["key"]] > 1:
            item["key"] = f"{item['key']}-{seen[item['key']]}"[:80]
    return sorted(found, key=lambda s: (s["direction"] != "in", -s["amount"], s["key"]))


def service_name(counterparty: str, merchant) -> str:
    """The service's own name, where a statement wraps it in the bank's words or capitals:
    "Оплата услуг: YouTube Premium" is YouTube Premium, "NETFLIX.COM" is Netflix."""
    text = f" {plain(counterparty)} "
    found = max(
        (plain(p) for p in merchant.patterns if f" {plain(p)} " in text), key=len, default=""
    )
    if not found or found == plain(merchant.name):
        return merchant.name
    said = re.search(
        r"\W+".join(re.escape(word) for word in found.split()), counterparty, re.IGNORECASE
    )
    return said.group(0) if said else merchant.name


def overlaps(recurring: list[dict], catalog: MerchantRules) -> list[dict]:
    """Groups of subscriptions that cover the same thing (music, video).

    In each group `keep` is the one that covers the most things (the cheapest on a tie) and
    `could_save` is what the others cost a month.
    """
    members: dict[str, list[dict]] = defaultdict(list)
    for item in recurring:
        if item["direction"] != "out":
            continue
        merchant = catalog.match(item["counterparty"], "out")
        things = catalog.bundles.covers.get(merchant.id, []) if merchant else []
        for thing in things:
            members[thing].append(
                {
                    "key": item["key"],
                    "counterparty": service_name(item["counterparty"], merchant),
                    "amount": item["amount"],
                    "covers": list(things),
                }
            )
    groups = []
    for thing in catalog.bundles.things:
        items = sorted(members.get(thing, []), key=lambda m: (-len(m["covers"]), m["amount"]))
        if len(items) < 2:
            continue
        groups.append(
            {
                "covers": thing,
                "label": list(catalog.bundles.things[thing]),
                "items": items,
                "keep": items[0]["key"],
                "monthly_total": sum(m["amount"] for m in items),
                "could_save": sum(m["amount"] for m in items[1:]),
            }
        )
    return groups
