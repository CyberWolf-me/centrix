"""What every action executor shares: its shape, its errors and how amounts are written."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import Business
from app.lang import pick
from app.plan import fmt


class ActionError(Exception):
    """An action cannot be started, carried out or undone. The text is for the user;
    `status` is the HTTP status the API answers with."""

    def __init__(self, uz: str, ru: str, en: str, status: int = 409):
        super().__init__(en)
        self.texts = (uz, ru, en)
        self.status = status

    def text(self, lang: str | None) -> str:
        return pick(lang, *self.texts)


@dataclass
class Outcome:
    """What an executor leaves behind: the receipt, and how to take the action back."""

    receipt: dict  # {title, lines: [{label, value}], reference} and, for drafts, the draft
    undo: dict | None = None  # {type, params} for app.actions.registry.INVERSES; None: a draft


class Action:
    """One kind of action on one set of checked parameters.

    Subclasses give: `type`, `Params` (a pydantic model), `title(lang)`, `steps(lang)` (the
    3-5 first-person lines the browser ticks off) and `run(lang, reference)`, which changes
    the bank or the ledger inside the caller's transaction and never commits.
    """

    type: ClassVar[str]
    Params: ClassVar[type[BaseModel]]
    # The user may change the amount when approving.
    amount_editable: ClassVar[bool] = False
    # The parameters that say what the action is about (not how much): two proposals of the
    # same kind with the same target are the same card. See app.proposals.service.create.
    target: ClassVar[tuple[str, ...]] = ()

    def __init__(self, db: Session, business: Business, params: BaseModel):
        self.db = db
        self.business = business
        self.p = params

    @classmethod
    def moves(cls, params: BaseModel) -> int:
        """So'm this action moves; the mandate's limit is compared with it."""
        return int(getattr(params, "amount", 0) or 0)

    def title(self, lang: str) -> str:
        raise NotImplementedError

    def steps(self, lang: str) -> list[str]:
        raise NotImplementedError

    def run(self, lang: str, reference: str) -> Outcome:
        raise NotImplementedError


def som(amount: int, lang: str) -> str:
    """4000000 -> '4 000 000 so'm' / '... сум' / '... UZS'."""
    return fmt.money(amount, lang)


def percent(rate: float, lang: str) -> str:
    """21.0 -> '21%'; 21.5 -> '21,5%' ('21.5%' in English)."""
    decimals = next((d for d in (0, 1) if abs(rate - round(rate, d)) < 1e-9), 2)
    return f"{fmt.number(rate, decimals, lang)}%"


def day(value, lang: str) -> str:
    """A date as people write it: '2026-yil 21-noyabr', '21 ноября 2026 г.', '21 November 2026'."""
    return fmt.long_date(value.isoformat(), lang)


def line(label: str, value: str) -> dict:
    return {"label": label, "value": value}


def practice_bank_line(lang: str) -> dict:
    """Every receipt says plainly where the action took place."""
    return line(
        pick(lang, "Qayerda", "Где", "Where"),
        pick(lang, "Amaliyot banki", "Учебный банк", "Practice bank"),
    )
