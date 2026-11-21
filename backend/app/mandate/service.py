"""The mandate of a workspace: one rule per kind of action.

`auto`: Centrix may do it without asking, up to `limit` so'm (above the limit it asks);
`ask`: it always asks; `never`: it may not do it at all, even when the user presses approve.
The defaults (docs/SPEC-money.md, section 6) are written the first time a workspace's mandate
is read. Nothing here commits: the caller's transaction does.
"""

from __future__ import annotations

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.money.models import Mandate

TIERS = ("auto", "ask", "never")
Decision = Literal["auto", "ask", "blocked"]

# Every action type with its default tier and limit (so'm; the limit applies to `auto`).
DEFAULTS: dict[str, tuple[str, int]] = {
    "transfer": ("ask", 0),
    "open_deposit": ("ask", 0),
    "cancel_subscription": ("ask", 0),
    "set_sweep": ("ask", 0),
    "set_setaside": ("auto", 1_000_000),
    "open_pot": ("ask", 0),
    "order_card": ("ask", 0),
    "prepare_declaration": ("ask", 0),
    "send_reminder": ("ask", 0),
    "loan_application": ("never", 0),
    "schedule_payment": ("ask", 0),
}


def _rows(db: Session, business_id: str) -> dict[str, Mandate]:
    rows = db.scalars(select(Mandate).where(Mandate.business_id == business_id))
    return {row.action_type: row for row in rows}


def _ensure(db: Session, business_id: str) -> dict[str, Mandate]:
    """The workspace's rules, with the default written for every action type that has none."""
    rows = _rows(db, business_id)
    missing = [kind for kind in DEFAULTS if kind not in rows]
    if not missing:
        return rows
    for kind in missing:
        tier, limit = DEFAULTS[kind]
        rows[kind] = Mandate(business_id=business_id, action_type=kind, tier=tier, limit=limit)
        db.add(rows[kind])
    db.flush()
    return rows


def view(rows: dict[str, Mandate]) -> list[dict]:
    out = []
    for kind, (tier, limit) in DEFAULTS.items():
        row = rows.get(kind)
        out.append(
            {
                "action_type": kind,
                "tier": row.tier if row else tier,
                "limit": row.limit if row else limit,
            }
        )
    return out


def rules(db: Session, business_id: str) -> list[dict]:
    """`[{action_type, tier, limit}]` for every action type, in a fixed order."""
    return view(_ensure(db, business_id))


def set_rules(db: Session, business_id: str, rules: list[dict]) -> list[dict]:
    """Change some rules; the others stay. Raises ValueError for a rule that makes no sense."""
    checked: list[tuple[str, str, int]] = []
    for rule in rules:
        kind, tier, limit = rule.get("action_type"), rule.get("tier"), rule.get("limit", 0)
        if kind not in DEFAULTS:
            raise ValueError(f"unknown action type: {kind}")
        if tier not in TIERS:
            raise ValueError(f"unknown tier for {kind}: {tier} (auto, ask or never)")
        if limit is None:
            limit = 0
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError(f"the limit for {kind} must be a whole number of so'm, 0 or more")
        checked.append((kind, tier, limit))
    rows = _ensure(db, business_id)
    for kind, tier, limit in checked:
        rows[kind].tier = tier
        rows[kind].limit = limit
    db.flush()
    return view(rows)


def decide(db: Session, business_id: str, action_type: str, amount: int = 0) -> Decision:
    """What the mandate says about one action of `amount` so'm (0 when no money moves)."""
    if action_type not in DEFAULTS:
        return "blocked"
    row = _ensure(db, business_id)[action_type]
    if row.tier == "never":
        return "blocked"
    if row.tier == "auto" and amount <= row.limit:
        return "auto"
    return "ask"


def tier(db: Session, business_id: str, action_type: str, amount: int = 0) -> str:
    """The same decision in the words a proposal stores: auto | ask | never."""
    decision = decide(db, business_id, action_type, amount)
    return "never" if decision == "blocked" else decision
