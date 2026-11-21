"""Tables of the money engine: the ledger, offers, proposals, the practice bank, the mandate.

All rows hang off a workspace (the `business` table). Amounts are whole so'm. See
docs/SPEC-money.md for the contract these tables serve.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _now() -> datetime:
    return datetime.now(UTC)


def _workspace() -> Mapped[str]:
    return mapped_column(ForeignKey("business.id", ondelete="CASCADE"), index=True)


class Txn(Base):
    """One movement of money: a statement line, a voice entry or a practice-bank operation."""

    __tablename__ = "txn"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    date: Mapped[date]
    amount: Mapped[int]  # always positive; `direction` says which way
    direction: Mapped[str] = mapped_column(String(4))  # in | out
    counterparty: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str] = mapped_column(Text, default="")
    channel: Mapped[str] = mapped_column(String(12), default="card")  # card | cash | transfer
    source: Mapped[str] = mapped_column(
        String(12), default="statement"
    )  # statement|voice|manual|bank
    account: Mapped[str] = mapped_column(String(12), default="card")  # card | cash
    category: Mapped[str] = mapped_column(String(32), default="other")
    lane: Mapped[str] = mapped_column(String(12), default="personal")  # personal | business
    tax_class: Mapped[str | None] = mapped_column(String(24), default=None)
    recurring_key: Mapped[str | None] = mapped_column(String(80), default=None)
    confidence: Mapped[float] = mapped_column(default=1.0)
    needs_review: Mapped[bool] = mapped_column(default=False)
    balance_after: Mapped[int | None] = mapped_column(default=None)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    __table_args__ = (Index("ix_txn_business_date", "business_id", "date", "id"),)


class Obligation(Base):
    """Money owed either way: lent, borrowed, an instalment plan, a loan, a receivable."""

    __tablename__ = "obligation"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    # lent | borrowed | instalment | loan | gap | receivable | payable
    kind: Mapped[str] = mapped_column(String(12))
    counterparty: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[int]
    monthly: Mapped[int | None] = mapped_column(default=None)
    due: Mapped[date | None] = mapped_column(default=None)
    months_left: Mapped[int | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(String(8), default="open")  # open | closed
    source: Mapped[str] = mapped_column(String(12), default="manual")
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Offer(Base):
    """A product on the market: a deposit, a loan, a cashback card, a cheaper plan."""

    __tablename__ = "offer"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    run_id: Mapped[int | None] = mapped_column(default=None)
    kind: Mapped[str] = mapped_column(String(12))  # deposit | loan | cashback | plan
    bank: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(Text, default="")
    rate: Mapped[float]  # percent a year
    term_months: Mapped[int | None] = mapped_column(default=None)
    min_amount: Mapped[int] = mapped_column(default=0)
    max_amount: Mapped[int | None] = mapped_column(default=None)
    flexible: Mapped[bool] = mapped_column(default=False)  # deposits: withdraw any time
    capitalised: Mapped[bool] = mapped_column(default=False)
    url: Mapped[str] = mapped_column(Text, default="")
    as_of: Mapped[date | None] = mapped_column(default=None)
    source: Mapped[str] = mapped_column(String(8), default="file")  # web | file
    fact_id: Mapped[int | None] = mapped_column(default=None)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Proposal(Base):
    """One thing the agent suggests doing, as the user sees it and approves it."""

    __tablename__ = "proposal"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    run_id: Mapped[int | None] = mapped_column(default=None)
    kind: Mapped[str] = mapped_column(String(32))
    lane: Mapped[str] = mapped_column(String(12), default="personal")
    language: Mapped[str] = mapped_column(String(8), default="uz")
    title: Mapped[str] = mapped_column(Text)
    steps: Mapped[dict] = mapped_column(JSON)  # analysis, understanding, decision, action
    # The same words in each language: {lang: {title, steps, impact_label, risks, figures}}.
    words: Mapped[dict | None] = mapped_column(JSON, default=dict)
    impact_monthly: Mapped[int] = mapped_column(default=0)
    impact_yearly: Mapped[int] = mapped_column(default=0)
    impact_label: Mapped[str] = mapped_column(Text, default="")
    risks: Mapped[list] = mapped_column(JSON, default=list)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    action: Mapped[dict] = mapped_column(JSON, default=dict)  # {type, params}
    tier: Mapped[str] = mapped_column(String(8), default="ask")  # auto | ask | never
    confidence: Mapped[str] = mapped_column(String(8), default="high")
    author: Mapped[str] = mapped_column(String(8), default="rules")  # agent | rules
    # proposed | approved | executing | done | declined | undone | failed
    status: Mapped[str] = mapped_column(String(12), default="proposed")
    created_at: Mapped[datetime] = mapped_column(default=_now)
    decided_at: Mapped[datetime | None] = mapped_column(default=None)


class BankAccount(Base):
    """An account in the practice bank: the card, a deposit, a pot."""

    __tablename__ = "bank_account"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    kind: Mapped[str] = mapped_column(String(8))  # card | deposit | pot
    name: Mapped[str] = mapped_column(Text)
    bank: Mapped[str] = mapped_column(String(80), default="")
    balance: Mapped[int] = mapped_column(default=0)
    rate: Mapped[float | None] = mapped_column(default=None)
    opened_on: Mapped[date | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(String(8), default="open")  # open | closed
    meta: Mapped[dict] = mapped_column(JSON, default=dict)


class BankRule(Base):
    """A standing instruction in the practice bank."""

    __tablename__ = "bank_rule"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    kind: Mapped[str] = mapped_column(String(12))  # sweep | setaside | scheduled
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class BankCancelled(Base):
    """A recurring payment the user stopped."""

    __tablename__ = "bank_cancelled"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    recurring_key: Mapped[str] = mapped_column(String(80))
    counterparty: Mapped[str] = mapped_column(Text, default="")
    amount: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class ActionLog(Base):
    """Every action carried out for the user: what was approved, what happened, how to undo it."""

    __tablename__ = "action_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    proposal_id: Mapped[int | None] = mapped_column(default=None)
    type: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(Text, default="")
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(8), default="running")  # running|done|undone|failed
    steps: Mapped[list] = mapped_column(JSON, default=list)
    receipt: Mapped[dict] = mapped_column(JSON, default=dict)
    undo: Mapped[dict] = mapped_column(JSON, default=dict)  # {type, params}; empty: cannot undo
    approved_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    decided_by: Mapped[str] = mapped_column(String(8), default="user")  # user | mandate
    undo_until: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    undone_at: Mapped[datetime | None] = mapped_column(default=None)


class Mandate(Base):
    """What the agent may do on its own, per kind of action."""

    __tablename__ = "mandate"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = _workspace()
    action_type: Mapped[str] = mapped_column(String(32))
    tier: Mapped[str] = mapped_column(String(8), default="ask")  # auto | ask | never
    limit: Mapped[int] = mapped_column(default=0)  # so'm; applies to `auto`

    __table_args__ = (Index("ix_mandate_business_type", "business_id", "action_type", unique=True),)
