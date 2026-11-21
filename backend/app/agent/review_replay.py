"""Recordings of real reviews, and their replay (the sample personas).

A real AI review of each sample persona was recorded once per language: what the agent
said while it researched (searches, pages read, with their real timing), the offers it took
from the banks' own pages, and the words it wrote for each finding.
`scripts/record_review.py` makes them.

The first review of an unchanged sample persona replays its recording through the same
pipeline as a live review. Everything the calculators do is done again, now: reading and
sorting the statement, the figures, the findings, the mandate, the practice bank. Only the
web research and the wording come from the recording:

- the recorded lines reach the screen at the recorded pace (idle gaps capped);
- each recorded offer is stored with the date it was read on, and says so;
- the recorded words go through the same number checker as a live review's; whatever it
  no longer accepts (a calculator or a rule changed since) keeps the plain wording.

The run is marked as a replay (`detail` starts with "replay="), and the screen says so.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import replace
from datetime import UTC, date
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import review
from app.agent import review_plain as plain
from app.agent.runs import RunLog
from app.agent.tools import ToolContext
from app.config import get_settings
from app.db import AgentRun, Business, Event
from app.lang import normal, pick
from app.money.models import BankAccount, Obligation, Offer, Proposal, Txn
from app.plan import fmt

log_ = logging.getLogger(__name__)

RECORDINGS_DIR = Path(__file__).resolve().parent / "review_recordings"
REPLAY_PREFIX = "replay="  # the same mark as a replayed plan run (app.agent.recording)
GAP_CAP_SECONDS = 2.5  # a replay never sits idle longer than this
# What the agent said while researching; the rest of a review is made again by the code.
SAID = ("note", "search", "read")
_OFFER_FIELDS = (
    "kind",
    "bank",
    "name",
    "rate",
    "term_months",
    "min_amount",
    "max_amount",
    "flexible",
    "capitalised",
    "url",
    "note",
)
_WORDS = ("analysis", "understanding", "decision")


def persona_of(db: Session, business: Business) -> str | None:
    """The sample persona a workspace was filled with, if it was."""
    card = db.scalars(
        select(BankAccount)
        .where(BankAccount.business_id == business.id, BankAccount.kind == "card")
        .order_by(BankAccount.id)
    ).first()
    return (card.meta or {}).get("persona") if card is not None else None


def fingerprint(db: Session, business: Business) -> str | None:
    """What makes a workspace the same for a recording: its persona and its statement."""
    persona = persona_of(db, business)
    if not persona:
        return None
    rows = db.execute(
        select(Txn.date, Txn.amount, Txn.direction, Txn.counterparty)
        .where(Txn.business_id == business.id, Txn.source == "statement")
        .order_by(Txn.date, Txn.id)
    ).all()
    data = [persona, [[d.isoformat(), amount, way, who] for d, amount, way, who in rows]]
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


@lru_cache(maxsize=16)
def _load(path: str, mtime: float) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def recordings(folder: Path | None = None) -> list[tuple[Path, dict]]:
    out = []
    for path in sorted((folder or RECORDINGS_DIR).glob("*.json")):
        try:
            out.append((path, _load(str(path), path.stat().st_mtime)))
        except (OSError, ValueError):
            log_.warning("unreadable recording %s", path)
    return out


def find(db: Session, business: Business, lang: str, folder: Path | None = None):
    """The recording for this workspace in this language, or None: (name, recording)."""
    print_ = fingerprint(db, business)
    if print_ is None:
        return None
    for path, recording in recordings(folder):
        meta = recording.get("meta", {})
        if meta.get("fingerprint") == print_ and meta.get("lang") == normal(lang):
            return path.stem, recording
    return None


def is_replay(run: AgentRun) -> bool:
    return (run.detail or "").startswith(REPLAY_PREFIX)


def _match(db: Session, action: dict) -> str:
    """What a finding does, in a form that is the same in any database: rows are named by
    what they are (an offer by its bank, product and term; a debt by who owes how much; the
    payments by how many there are) instead of by their row numbers."""
    data = json.loads(json.dumps(action or {}))
    params = data.get("params") if isinstance(data.get("params"), dict) else data
    if isinstance(params.get("offer_id"), int):
        offer = db.get(Offer, params["offer_id"])
        params["offer_id"] = (
            None if offer is None else [offer.kind, offer.bank, offer.name, offer.term_months]
        )
    if isinstance(params.get("obligation_id"), int):
        owed = db.get(Obligation, params["obligation_id"])
        params["obligation_id"] = None if owed is None else [owed.counterparty, owed.amount]
    if isinstance(params.get("txn_ids"), list):
        # None at all is the same as not saying (a stored proposal spells the empty list out).
        count = len(params.pop("txn_ids"))
        if count:
            params["txn_ids"] = count
    return json.dumps(data, sort_keys=True, ensure_ascii=False)


# ---------------------------------------------------------------- recording


def _seconds(when, start) -> float:
    return max(0.0, (when.replace(tzinfo=UTC) - start.replace(tzinfo=UTC)).total_seconds())


def export(db: Session, run_id: int) -> dict:
    """A finished AI review as a recording: its research and its words."""
    run = db.get(AgentRun, run_id)
    business = db.get(Business, run.business_id)
    events = [
        e
        for e in db.scalars(
            select(Event).where(Event.business_id == run.business_id).order_by(Event.id)
        )
        if e.payload.get("run_id") == run.id
    ]
    offers = list(
        db.scalars(
            select(Offer).where(Offer.run_id == run.id, Offer.source == "web").order_by(Offer.id)
        )
    )
    index = {offer.id: n for n, offer in enumerate(offers)}
    timeline: list[dict] = []
    researching, start = False, None
    for event in events:
        payload = event.payload
        if event.type == "run.step":
            researching = payload.get("step") == "research"
            continue
        if event.type != "run.activity" or not researching:
            continue
        kind = payload.get("kind")
        if kind == "search" and payload.get("topic") == "web":
            break  # from here on the review lists our dated file: made again on replay
        if start is None:
            start = event.created_at
        at = round(_seconds(event.created_at, start), 2)
        if kind == "offer":
            number = index.get((payload.get("offer") or {}).get("id"))
            if number is not None:
                timeline.append(
                    {"t": at, "do": "offer", "offer": number, "quote": payload.get("quote")}
                )
        elif kind in SAID:
            said = {k: v for k, v in payload.items() if k not in ("run_id",)}
            timeline.append({"t": at, "do": "say", **said})
    words = []
    for proposal in db.scalars(
        select(Proposal).where(Proposal.run_id == run.id).order_by(Proposal.id)
    ):
        if proposal.author != "agent":
            continue
        steps = proposal.steps or {}
        words.append(
            {
                "kind": proposal.kind,
                "match": _match(db, proposal.action),
                "title": proposal.title,
                **{key: steps.get(key, "") for key in _WORDS},
                "risks": list(proposal.risks or []),
            }
        )
    return {
        "meta": {
            "persona": persona_of(db, business),
            "kind": business.kind,
            "lang": run.language,
            "fingerprint": fingerprint(db, business),
            "recorded_on": run.started_at.date().isoformat(),
            "seconds": round(_seconds(run.finished_at, run.started_at), 1),
        },
        "timeline": timeline,
        "offers": [
            {
                **{field: getattr(offer, field) for field in _OFFER_FIELDS},
                "as_of": (offer.as_of or run.started_at.date()).isoformat(),
            }
            for offer in offers
        ],
        "words": words,
    }


# ---------------------------------------------------------------- replay


def _offer(ctx: ToolContext, data: dict) -> Offer:
    """The recorded offer as a row of this workspace, with the date it was read on."""
    key = (data["kind"], data["bank"], data["name"], data.get("term_months"))
    offer = next(
        (o for o in plain.known_offers(ctx) if (o.kind, o.bank, o.name, o.term_months) == key),
        None,
    )
    if offer is None:
        offer = Offer(
            business_id=ctx.business.id,
            kind=data["kind"],
            bank=data["bank"],
            name=data["name"],
            rate=data["rate"],
        )
        ctx.db.add(offer)
    for field in _OFFER_FIELDS:
        setattr(offer, field, data.get(field))
    offer.min_amount = data.get("min_amount") or 0
    offer.flexible = bool(data.get("flexible"))
    offer.capitalised = bool(data.get("capitalised"))
    offer.url = data.get("url") or ""
    offer.note = data.get("note") or ""
    offer.run_id = ctx.run_id
    offer.as_of = date.fromisoformat(data["as_of"])
    offer.source = "web"
    ctx.db.flush()
    return offer


def _research(log: RunLog, ctx: ToolContext, recording: dict, cap: float) -> None:
    lang = ctx.lang
    offers = recording.get("offers", [])
    before = 0.0
    for item in recording.get("timeline", []):
        at = float(item.get("t", before))
        gap, before = at - before, at
        if gap > 0 and cap > 0:
            plain._pause(min(gap, cap))
        if item.get("do") == "say":
            payload = {k: v for k, v in item.items() if k not in ("t", "do", "kind", "text")}
            log.activity(item.get("kind", "note"), item.get("text", ""), **payload)
        elif item.get("do") == "offer" and 0 <= int(item.get("offer", -1)) < len(offers):
            offer = _offer(ctx, offers[int(item["offer"])])
            shown = fmt.rate(offer.rate / 100, lang)
            day = fmt.short_date(offer.as_of.isoformat(), lang)
            log.activity(
                "offer",
                pick(
                    lang,
                    f"{offer.bank}, «{offer.name}»: yillik {shown}. Bank sahifasida {day} o'qilgan.",
                    f"{offer.bank}, «{offer.name}»: {shown} годовых. Прочитано на странице банка {day}.",
                    f"{offer.bank}, “{offer.name}”: {shown} a year. Read on the bank's page on {day}.",
                ),
                url=offer.url,
                topic="offers",
                offer=plain.offer_fact(offer),
                quote=item.get("quote"),
            )


def _wording(ctx: ToolContext, state, recording: dict) -> int:
    """Give each finding the words recorded for it, through the live number check."""
    used = 0
    for index, item in enumerate(state.found):
        match = _match(ctx.db, item.action)
        words = next(
            (
                w
                for w in recording.get("words", [])
                if w.get("kind") == item.kind and w.get("match") == match
            ),
            None,
        )
        if words is None:
            continue
        out = review.propose_action(
            ctx,
            {
                "finding": index,
                "title": words.get("title"),
                **{key: words.get(key) for key in _WORDS},
                "risks": words.get("risks") or [],
            },
        )
        used += 1 if out.get("saved") else 0
    return used


def _recorded_words(ctx: ToolContext, found: list) -> None:
    """Give the findings, worded in `ctx.lang`, the words recorded in that language (when this
    workspace has a recording in it); the same number check applies."""
    hit = find(ctx.db, ctx.business, ctx.lang)
    if hit is None:
        return
    key = -abs(ctx.run_id or 1)
    state = review._State(log=None, analysis=None, banks={}, found=found)
    review._STATES[key] = state
    try:
        _wording(replace(ctx, run_id=key), state, hit[1])
    finally:
        review._STATES.pop(key, None)


def replay(log: RunLog, ctx: ToolContext, name: str, recording: dict, cap: float | None = None):
    """Make the review again, with the recorded research and words."""
    settings = get_settings()
    pause = settings.example_step_seconds / 2
    if cap is None:
        cap = GAP_CAP_SECONDS if pause > 0 else 0.0
    analysis = plain.analyse(ctx)
    state = review._State(log=log, analysis=analysis, banks={})
    review._STATES[ctx.run_id or 0] = state
    try:
        plain.scan(log, ctx, analysis, pause)
        plain.sort(log, ctx, analysis, pause)
        plain.first_figures(log, ctx, analysis, pause)
        plain.taxes(log, ctx, analysis, pause)
        log.step("research")
        _research(log, ctx, recording, cap)
        offers = plain.offers_from_file(log, ctx, pause)
        plain.investments(log, ctx, pause)
        plain.count(log, ctx, analysis, offers, pause)
        state.found = plain.candidates(ctx, analysis, offers)
        _wording(ctx, state, recording)
        words = plain.in_every_language(ctx, state.found, offers, _recorded_words)
        made = plain.propose(log, ctx, state.found, pause, words=words)
        log.finish("done", f"{REPLAY_PREFIX}{name} of: {plain.closing(ctx.lang, made)}")
    finally:
        review._STATES.pop(ctx.run_id or 0, None)
