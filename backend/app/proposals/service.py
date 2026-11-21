"""Proposals: creating one, showing it, and moving it through its life.

proposed -> executing -> done -> undone, or proposed -> declined, or executing -> failed.
Every change is told to the browser (`proposal.created`, `proposal.updated`). Nothing here
commits: the caller's transaction does.
"""

from __future__ import annotations

import importlib
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actions import registry
from app.actions.base import ActionError
from app.db import Business
from app.events import publish
from app.lang import at_home, normal
from app.mandate import service as mandate
from app.money.models import Offer, Proposal

STEP_KEYS = ("analysis", "understanding", "decision", "action")
CONFIDENCE = ("high", "medium", "low")


class NotReady(Exception):
    """A part of the money engine this needs is not there yet."""


def _stamp(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    return moment.replace(tzinfo=None).isoformat(timespec="seconds") + "Z"


def in_words(proposal: Proposal, lang: str | None) -> dict:
    """The proposal's words in `lang`: {language, title, steps, impact_label, risks, evidence}.
    A proposal is written in every language when it is made; one made before that, or by a
    hand that gave one language only, reads as it was written."""
    own = {
        "language": proposal.language,
        "title": proposal.title,
        "steps": proposal.steps,
        "impact_label": proposal.impact_label,
        "risks": proposal.risks,
        "evidence": proposal.evidence,
    }
    said = (proposal.words or {}).get(normal(lang)) if lang else None
    if not isinstance(said, dict) or not said.get("title") or normal(lang) == proposal.language:
        return own
    evidence = dict(proposal.evidence or {})
    figures = [dict(f) for f in evidence.get("figures") or [] if isinstance(f, dict)]
    labels = said.get("figures") or []
    if figures and len(labels) == len(figures):
        evidence["figures"] = [{**f, "label": label} for f, label in zip(figures, labels)]
    return {
        "language": normal(lang),
        "title": said["title"],
        "steps": {**proposal.steps, **(said.get("steps") or {})},
        "impact_label": said.get("impact_label") or "",
        "risks": said.get("risks") or [],
        "evidence": evidence,
    }


def _own_words(proposal: Proposal) -> dict:
    figures = (proposal.evidence or {}).get("figures") or []
    return {
        "title": proposal.title,
        "steps": proposal.steps,
        "impact_label": proposal.impact_label,
        "risks": proposal.risks,
        "figures": [str(f.get("label") or "") for f in figures if isinstance(f, dict)],
    }


def view(proposal: Proposal, lang: str | None = None) -> dict:
    action_type = (proposal.action or {}).get("type")
    executor = registry.REGISTRY.get(action_type)
    said = in_words(proposal, lang)
    return {
        "id": proposal.id,
        "run_id": proposal.run_id,
        "kind": proposal.kind,
        "lane": proposal.lane,
        "language": said["language"],
        "title": said["title"],
        "steps": said["steps"],
        "impact_monthly": proposal.impact_monthly,
        "impact_yearly": proposal.impact_yearly,
        "impact_label": said["impact_label"],
        "risks": said["risks"],
        "evidence": said["evidence"],
        # Every language it is written in, so the screen changes language at once.
        "words": {**(proposal.words or {}), proposal.language: _own_words(proposal)},
        "action": proposal.action,
        # The user may change the amount when approving (POST .../approve {amount}).
        "amount_editable": bool(executor and executor.amount_editable),
        "tier": proposal.tier,
        "confidence": proposal.confidence,
        "author": proposal.author,
        "status": proposal.status,
        "created_at": _stamp(proposal.created_at),
        "decided_at": _stamp(proposal.decided_at),
    }


def snapshot(proposal: Proposal) -> dict:
    """Exactly what the user is shown when deciding; kept with the action that follows."""
    return {
        "proposal_id": proposal.id,
        "title": proposal.title,
        "steps": proposal.steps,
        "impact_monthly": proposal.impact_monthly,
        "impact_yearly": proposal.impact_yearly,
        "impact_label": proposal.impact_label,
        "risks": proposal.risks,
        "action": proposal.action,
        "tier": proposal.tier,
    }


def list(db: Session, business_id: str, lang: str | None = None) -> list[dict]:
    """Every proposal of the workspace, in the order they were made, worded in `lang`."""
    rows = db.scalars(
        select(Proposal).where(Proposal.business_id == business_id).order_by(Proposal.id)
    )
    return [view(p, lang) for p in rows]


def _words(words: dict | None, own: str) -> dict:
    """The other languages' words, tidied like the proposal's own."""
    out: dict = {}
    for lang, said in (words or {}).items():
        if lang == own or lang not in ("uz", "ru", "en") or not isinstance(said, dict):
            continue
        title = at_home(str(said.get("title") or "").strip(), lang)
        if not title:
            continue
        steps = said.get("steps") or {}
        out[lang] = {
            "title": title,
            "steps": {key: at_home(str(steps.get(key) or ""), lang) for key in STEP_KEYS},
            "impact_label": at_home(str(said.get("impact_label") or ""), lang),
            "risks": [at_home(str(r), lang) for r in said.get("risks") or []],
            "figures": [str(label) for label in said.get("figures") or []],
        }
    return out


def get(db: Session, business_id: str, proposal_id: int) -> Proposal | None:
    proposal = db.get(Proposal, proposal_id)
    return proposal if proposal is not None and proposal.business_id == business_id else None


def _same_card(old: Proposal, run_id: int | None, kind: str, action: dict) -> bool:
    """Whether a new proposal takes the place of `old` (still waiting for an answer).

    Within one run only the very same action does. Against an earlier run, the same kind of
    proposal about the same thing does, whatever the amount or the offer: a review run again
    refreshes its cards instead of piling new ones on top.
    """
    if old.kind != kind or (old.action or {}).get("type") != action["type"]:
        return False
    if run_id is not None and old.run_id == run_id:
        return old.action == action
    return registry.target_of(old.action) == registry.target_of(action)


def create(
    db: Session,
    business: Business,
    *,
    run_id: int | None = None,
    kind: str,
    lane: str | None = None,
    lang: str | None = None,
    title: str,
    steps: dict,
    impact_monthly: int = 0,
    impact_yearly: int = 0,
    impact_label: str = "",
    risks: list[str] | None = None,
    evidence: dict | None = None,
    action: dict,
    confidence: str = "high",
    author: str = "rules",
    words: dict | None = None,
) -> Proposal:
    """Save a proposal and show it. Raises ActionError when the action is not one we can do.

    `words` holds the same proposal in other languages ({lang: {title, steps, impact_label,
    risks, figures}}); the screen then changes language without anything being made again.

    The tier comes from the workspace's mandate. A proposal of the same kind about the same
    thing that is still waiting for an answer is replaced (it keeps its id).
    """
    action = registry.validate(action)
    evidence = dict(evidence or {})
    if action["type"] == "prepare_declaration" and not action["params"].get("txn_ids"):
        # The pack lists the very rows the proposal points at.
        action["params"]["txn_ids"] = [int(i) for i in evidence.get("txn_ids") or []]
    # One language in every sentence: a name quoted in another alphabet is left out.
    language = normal(lang, normal(business.language))
    fields = {
        "run_id": run_id,
        "kind": kind,
        "lane": lane or ("business" if business.kind == "business" else "personal"),
        "language": language,
        "title": at_home(title.strip(), language),
        "steps": {key: at_home(str((steps or {}).get(key) or ""), language) for key in STEP_KEYS},
        "impact_monthly": int(impact_monthly or 0),
        "impact_yearly": int(impact_yearly or 0),
        "impact_label": at_home(impact_label or "", language),
        "risks": [at_home(str(r), language) for r in risks or []],
        "evidence": evidence,
        "words": _words(words, language),
        "action": action,
        "tier": mandate.tier(db, business.id, action["type"], registry.amount_of(action)),
        "confidence": confidence if confidence in CONFIDENCE else "medium",
        "author": "agent" if author == "agent" else "rules",
    }
    waiting = db.scalars(
        select(Proposal)
        .where(Proposal.business_id == business.id, Proposal.status == "proposed")
        .order_by(Proposal.id)
    ).all()
    same = [old for old in waiting if _same_card(old, run_id, kind, action)]
    if same:
        proposal = same[0]
        for name, value in fields.items():
            setattr(proposal, name, value)
        proposal.created_at = datetime.now(UTC)
        for extra in same[1:]:
            db.delete(extra)
    else:
        proposal = Proposal(business_id=business.id, status="proposed", **fields)
        db.add(proposal)
    db.flush()
    publish(db, business.id, "proposal.created", {"proposal": view(proposal)})
    return proposal


def set_status(db: Session, proposal: Proposal, status: str) -> None:
    proposal.status = status
    if status != "proposed" and proposal.decided_at is None:
        proposal.decided_at = datetime.now(UTC)
    db.flush()
    publish(db, proposal.business_id, "proposal.updated", {"id": proposal.id, "status": status})


def already_decided() -> ActionError:
    return ActionError(
        "Bu taklif bo'yicha qaror allaqachon qabul qilingan",
        "По этому предложению решение уже принято",
        "This proposal has already been decided",
    )


def ensure_waiting(proposal: Proposal) -> None:
    """Only a proposal still waiting for an answer can be approved, edited or declined."""
    if proposal.status != "proposed":
        raise already_decided()


def decline(db: Session, business: Business, proposal_id: int) -> Proposal:
    """The user says no. Raises ActionError (404, 409) when there is nothing to decline."""
    proposal = require(db, business.id, proposal_id)
    ensure_waiting(proposal)
    set_status(db, proposal, "declined")
    return proposal


def require(db: Session, business_id: str, proposal_id: int) -> Proposal:
    proposal = get(db, business_id, proposal_id)
    if proposal is None:
        raise ActionError(
            "Taklif topilmadi", "Предложение не найдено", "The proposal was not found", status=404
        )
    return proposal


def edit_amount(db: Session, business: Business, proposal: Proposal, amount: int) -> None:
    """The user approves another amount than the one proposed: the action is checked again
    and, for a deposit, the interest is worked out again by the deposit calculator."""
    ensure_waiting(proposal)
    action = registry.with_amount(proposal.action, amount)
    if action == proposal.action:
        return
    if action["type"] == "open_deposit":
        offer = db.get(Offer, action["params"]["offer_id"])
        if offer is not None and offer.business_id == business.id:
            try:
                deposit = importlib.import_module("app.money.calc.deposit")
            except ImportError as error:
                raise NotReady("app.money.calc.deposit") from error
            year = deposit.project(action["params"]["amount"], offer.rate, 12, offer.capitalised)
            proposal.impact_monthly = int(year["monthly_interest"])
            proposal.impact_yearly = int(year["total_interest"])
    proposal.action = action
    proposal.tier = mandate.tier(db, business.id, action["type"], registry.amount_of(action))
    db.flush()


def retier(db: Session, business_id: str) -> None:
    """After the mandate changed: the proposals still waiting show their new tier."""
    waiting = db.scalars(
        select(Proposal).where(Proposal.business_id == business_id, Proposal.status == "proposed")
    )
    for proposal in waiting:
        proposal.tier = mandate.tier(
            db, business_id, proposal.action["type"], registry.amount_of(proposal.action)
        )
