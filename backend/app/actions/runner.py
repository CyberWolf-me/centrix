"""Carrying an action out, step by step, and taking it back.

`start` is what the API calls: it writes the `ActionLog`, tells the browser the action began
and does the work in a background thread (inline when `run_in_background` is off, as in tests).
`execute` does the same in the caller's thread, start to finish.

The steps are paced so the screen can show each one; the change itself happens at the end in
one transaction together with its receipt, so an action either happened completely or not at
all. Whatever goes wrong, the action ends as `failed` with a sentence for the user and its
proposal never stays in `executing`.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import db as database
from app.actions import registry
from app.actions.base import ActionError
from app.bank import service as bank
from app.bank.service import BankError
from app.config import get_settings
from app.db import Business
from app.events import publish
from app.lang import normal, pick
from app.money.models import ActionLog, Proposal
from app.proposals import service as proposals

log = logging.getLogger(__name__)

UNDO_MINUTES = 15
# An action still "running" this long after it began was cut off (the server restarted).
STALE_SECONDS = 120
NOT_DONE = (
    "Amalni bajarib bo'lmadi. Hech narsa o'zgarmadi.",
    "Не удалось выполнить действие. Ничего не изменилось.",
    "The action could not be completed. Nothing was changed.",
)


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(moment: datetime) -> datetime:
    """SQLite gives times back without a zone; they are stored in UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _stamp(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    return moment.replace(tzinfo=None).isoformat(timespec="seconds") + "Z"


def reference(action: ActionLog) -> str:
    """CX-2026-000123: the year the action was made and its number."""
    return f"CX-{_aware(action.created_at).year}-{action.id:06d}"


def can_undo(action: ActionLog) -> bool:
    return (
        action.status == "done"
        and bool(action.undo)
        and action.undo_until is not None
        and _aware(action.undo_until) > _now()
    )


LANGS = ("uz", "ru", "en")


def _words(action: ActionLog) -> dict:
    """{lang: {title, steps, receipt}}: the action in the languages it was not carried out in."""
    words = (action.approved_snapshot or {}).get("words")
    return words if isinstance(words, dict) else {}


def view(action: ActionLog, lang: str | None = None) -> dict:
    said = _words(action).get(normal(lang)) if lang else None
    said = said if isinstance(said, dict) else {}
    texts = said.get("steps") or []
    steps = action.steps or []
    if len(texts) == len(steps):
        steps = [{**step, "text": text} for step, text in zip(steps, texts)]
    return {
        "id": action.id,
        "proposal_id": action.proposal_id,
        "type": action.type,
        "title": said.get("title") or action.title,
        "params": action.params,
        "status": action.status,
        "steps": steps,
        "receipt": (said.get("receipt") if action.receipt else None) or action.receipt or None,
        # Every language it is written in, so the screen changes language at once.
        "words": {
            **_words(action),
            normal((action.approved_snapshot or {}).get("lang")): {
                "title": action.title,
                "steps": [s.get("text") if isinstance(s, dict) else s for s in action.steps or []],
                "receipt": action.receipt or None,
            },
        },
        "decided_by": action.decided_by,
        "created_at": _stamp(action.created_at),
        "undo_until": _stamp(action.undo_until),
        "can_undo": can_undo(action),
        "undone_at": _stamp(action.undone_at),
    }


def views(db: Session, business_id: str, lang: str | None = None) -> list[dict]:
    """The workspace's actions, newest first, worded in `lang`."""
    rows = db.scalars(
        select(ActionLog).where(ActionLog.business_id == business_id).order_by(ActionLog.id.desc())
    )
    return [view(a, lang) for a in rows]


def _proposal(db: Session, action: ActionLog) -> Proposal | None:
    return db.get(Proposal, action.proposal_id) if action.proposal_id else None


# ---------------------------------------------------------------- carrying out


def begin(
    db: Session,
    business: Business,
    proposal: Proposal | None,
    action: dict,
    decided_by: str = "user",
    snapshot: dict | None = None,
    lang: str | None = None,
) -> ActionLog:
    """Write the action down and tell the browser it began. Raises ActionError for an action
    that is not valid (422) or a proposal that is no longer waiting (409); nothing is written
    then."""
    lang = normal(lang, normal(proposal.language if proposal else business.language))
    action = registry.validate(action)
    executor = registry.build(db, business, action)
    texts = executor.steps(lang)
    # The same title and steps in the other languages, for a screen that changes language.
    words: dict = {}
    for other in LANGS:
        if other != lang:
            try:
                words[other] = {"title": executor.title(other), "steps": executor.steps(other)}
            except Exception:
                log.exception("could not word action %s in %s", action["type"], other)
    if proposal is not None:
        # Taken in one statement, so two approvals at once cannot both start the action.
        taken = db.execute(
            update(Proposal)
            .where(Proposal.id == proposal.id, Proposal.status == "proposed")
            .values(status="executing")
            .execution_options(synchronize_session=False)
        )
        if not taken.rowcount:
            db.rollback()
            raise proposals.already_decided()
    entry = ActionLog(
        business_id=business.id,
        proposal_id=proposal.id if proposal else None,
        type=action["type"],
        title=executor.title(lang),
        params=action["params"],
        status="running",
        steps=[{"text": text, "at": None} for text in texts],
        approved_snapshot={**(snapshot or {}), "lang": lang, "words": words},
        decided_by="mandate" if decided_by == "mandate" else "user",
    )
    db.add(entry)
    db.flush()
    if proposal is not None:
        proposals.set_status(db, proposal, "executing")
    publish(
        db,
        business.id,
        "action.started",
        {
            "action": {
                "id": entry.id,
                "proposal_id": entry.proposal_id,
                "type": entry.type,
                "title": entry.title,
                "steps": texts,
                "words": words,
            }
        },
    )
    db.commit()
    return entry


def perform(db: Session, action_id: int) -> ActionLog:
    """Tick the steps off, then make the change. Always leaves the action finished."""
    entry = db.get(ActionLog, action_id)
    lang = normal((entry.approved_snapshot or {}).get("lang"))
    pause = get_settings().action_step_seconds
    try:
        business = db.get(Business, entry.business_id)
        executor = registry.build(db, business, {"type": entry.type, "params": entry.params})
        steps = [dict(step) for step in entry.steps]
        for index, step in enumerate(steps):
            step["at"] = _stamp(_now())
            entry.steps = [dict(s) for s in steps]
            publish(db, business.id, "action.step", {"action_id": entry.id, "index": index})
            db.commit()
            if pause > 0:
                time.sleep(pause)
        receipts = _receipts_elsewhere(db, business, entry, lang)
        executor = registry.build(db, business, {"type": entry.type, "params": entry.params})
        outcome = executor.run(lang, reference(entry))
        entry.receipt = outcome.receipt
        if receipts:
            words = {**_words(entry)}
            for other, receipt in receipts.items():
                words[other] = {**(words.get(other) or {}), "receipt": receipt}
            entry.approved_snapshot = {**(entry.approved_snapshot or {}), "words": words}
        entry.undo = outcome.undo or {}
        entry.undo_until = _now() + timedelta(minutes=UNDO_MINUTES) if outcome.undo else None
        entry.status = "done"
        publish(
            db,
            business.id,
            "action.finished",
            {
                "action_id": entry.id,
                "status": "done",
                "receipt": entry.receipt,
                "receipts": receipts,
                "undo_until": _stamp(entry.undo_until),
            },
        )
        proposal = _proposal(db, entry)
        if proposal is not None:
            proposals.set_status(db, proposal, "done")
        db.commit()
    except Exception as error:
        db.rollback()
        if isinstance(error, (ActionError, BankError)):
            message = error.text(lang)
        else:
            log.exception("action %s failed", action_id)
            message = pick(lang, *NOT_DONE)
        entry = _fail(db, action_id, message)
    return entry


def _receipts_elsewhere(db: Session, business: Business, entry: ActionLog, lang: str) -> dict:
    """The receipt in the other languages: the action is tried inside a savepoint that is
    rolled back, so only its words are kept. Nothing here may stop the action itself."""
    out: dict = {}
    for other in LANGS:
        if other == lang:
            continue
        try:
            spot = db.begin_nested()
            try:
                trial = registry.build(db, business, {"type": entry.type, "params": entry.params})
                out[other] = trial.run(other, reference(entry)).receipt
            finally:
                spot.rollback()
        except Exception:
            log.exception("could not word the receipt of action %s in %s", entry.id, other)
            return {}
    return out


def _fail(db: Session, action_id: int, message: str) -> ActionLog:
    entry = db.get(ActionLog, action_id)
    entry.status = "failed"
    entry.undo = {}
    entry.undo_until = None
    entry.receipt = {
        "title": entry.title,
        "lines": [],
        "reference": reference(entry),
        "error": message,
    }
    publish(
        db,
        entry.business_id,
        "action.finished",
        {"action_id": entry.id, "status": "failed", "receipt": entry.receipt, "message": message},
    )
    proposal = _proposal(db, entry)
    if proposal is not None:
        proposals.set_status(db, proposal, "failed")
    db.commit()
    return entry


def _in_background(action_id: int) -> None:
    with database.session() as db:
        try:
            perform(db, action_id)
        except Exception:
            log.exception("action %s could not be finished", action_id)


def execute(
    db: Session,
    business: Business,
    proposal: Proposal | None,
    action: dict,
    decided_by: str = "user",
    snapshot: dict | None = None,
    lang: str | None = None,
) -> ActionLog:
    """Carry an action out now, in this thread. Returns it finished: `done` or `failed`."""
    entry = begin(db, business, proposal, action, decided_by, snapshot, lang)
    return perform(db, entry.id)


def start(
    db: Session,
    business: Business,
    proposal: Proposal | None,
    action: dict,
    decided_by: str = "user",
    snapshot: dict | None = None,
    lang: str | None = None,
) -> ActionLog:
    """Begin an action and carry it out in the background; the browser follows the events."""
    entry = begin(db, business, proposal, action, decided_by, snapshot, lang)
    if get_settings().run_in_background:
        threading.Thread(target=_in_background, args=(entry.id,), daemon=True).start()
        return entry
    return perform(db, entry.id)


def recover(db: Session, business_id: str) -> None:
    """Close actions that were cut off half way (the server stopped while one was running),
    so neither they nor their proposals stay unfinished for ever. Nothing had changed yet:
    the change is the last thing an action does."""
    pause = max(0.0, get_settings().action_step_seconds)
    running = db.scalars(
        select(ActionLog).where(ActionLog.business_id == business_id, ActionLog.status == "running")
    ).all()
    for entry in running:
        allowed = STALE_SECONDS + pause * len(entry.steps or [])
        if (_now() - _aware(entry.created_at)).total_seconds() > allowed:
            lang = normal((entry.approved_snapshot or {}).get("lang"))
            _fail(db, entry.id, pick(lang, *NOT_DONE))


# ---------------------------------------------------------------- taking back


def undo(db: Session, business: Business, action_id: int, lang: str | None = None) -> ActionLog:
    """Take a finished action back. Raises ActionError when it cannot be (404, 409)."""
    entry = db.get(ActionLog, action_id)
    if entry is None or entry.business_id != business.id:
        raise ActionError("Amal topilmadi", "Действие не найдено", "The action was not found", 404)
    if entry.status == "undone":
        raise ActionError(
            "Bu amal allaqachon bekor qilingan",
            "Это действие уже отменено",
            "This action has already been undone",
        )
    if entry.status != "done":
        raise ActionError(
            "Faqat bajarilgan amalni bekor qilish mumkin",
            "Отменить можно только выполненное действие",
            "Only a finished action can be undone",
        )
    inverse = registry.INVERSES.get((entry.undo or {}).get("type"))
    if inverse is None:
        raise ActionError(
            "Bu amalni bekor qilib bo'lmaydi: u faqat qoralama tayyorlagan",
            "Это действие нельзя отменить: оно только подготовило черновик",
            "This action cannot be undone: it only prepared a draft",
        )
    if entry.undo_until is None or _aware(entry.undo_until) <= _now():
        raise ActionError(
            f"Bekor qilish muddati o'tdi ({UNDO_MINUTES} daqiqa)",
            f"Время для отмены истекло ({UNDO_MINUTES} минут)",
            f"The time to undo this has passed ({UNDO_MINUTES} minutes)",
        )
    try:
        inverse(db, business, entry.undo.get("params") or {})
        entry.status = "undone"
        entry.undone_at = _now()
        bank.notify(db, business.id)
        publish(db, business.id, "action.undone", {"action_id": entry.id})
        proposal = _proposal(db, entry)
        if proposal is not None:
            proposals.set_status(db, proposal, "undone")
        db.commit()
    except BankError as error:
        db.rollback()
        raise ActionError(*error.texts) from error
    except Exception:
        db.rollback()
        raise
    return entry
