"""The money engine over HTTP (docs/SPEC-money.md, section 7): a workspace's whole state,
its ledger, the proposals the user approves or declines, the actions that follow and their
undo, the mandate, and the files prepared for the user.

Events (proposal.*, action.*, bank.updated) arrive on the existing stream,
GET /api/businesses/{id}/events.

The analysis itself lives in `app.money` (view, ingest, personas, calc). It is imported when a
request needs it; while a part is not there the request answers 503 and the rest keeps working.

Routes are grouped below by what they serve: workspace, ledger, proposals and actions,
mandate, files. New ones (runs, samples) go in the group they belong to.
"""

from __future__ import annotations

import importlib
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actions import registry, runner
from app.actions.base import ActionError
from app.actions.drafts import pack_path
from app.agent import runs
from app.bank import service as bank
from app.db import Business, InputSet, get_db
from app.lang import Lang, known, normal
from app.mandate import service as mandate
from app.money.models import Offer, Txn
from app.money.rules import load_investments
from app.proposals import service as proposals

router = APIRouter(prefix="/api")
Db = Annotated[Session, Depends(get_db)]

MAX_STATEMENT = 10 * 1024 * 1024
# The demo personas: the kind of workspace each one is, and its `business_type`.
PERSONAS = {
    "sardor": ("personal", "personal"),
    "shirin": ("business", "confectionery"),
    "aziza": ("business", "tutoring"),
}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _workspace(db: Session, workspace_id: str) -> Business:
    business = db.get(Business, workspace_id)
    if business is None or business.kind not in ("personal", "business"):
        raise HTTPException(404, "no such workspace")
    return business


def _engine(name: str):
    """A module of the money engine (`app.money.<name>`), or 503 while it is not there."""
    try:
        return importlib.import_module(f"app.money.{name}")
    except ImportError as error:
        raise HTTPException(503, f"the money engine is not ready: app.money.{name}") from error


def _refused(error: ActionError, lang: str) -> HTTPException:
    return HTTPException(error.status, error.text(lang))


# ---------------------------------------------------------------- workspace


class WorkspaceIn(BaseModel):
    # Not needed with a persona: the persona says what kind of workspace it is.
    kind: Literal["personal", "business"] | None = None
    language: Lang = "uz"
    persona: Literal["sardor", "shirin", "aziza"] | None = None
    # See docs/SPEC-money.md, section 1; stored as the first input version.
    profile: dict | None = None


@router.post("/workspaces", status_code=201)
def create_workspace(body: WorkspaceIn, db: Db) -> dict:
    """A new personal or business workspace; with `persona`, filled with that persona's
    ledger, profile and card."""
    if body.persona:
        kind, business_type = PERSONAS[body.persona]
    elif body.kind:
        kind = body.kind
        activity = str((body.profile or {}).get("activity") or "").strip()
        business_type = "personal" if kind == "personal" else (activity[:40] or "business")
    else:
        raise HTTPException(422, "give the kind of workspace (personal or business) or a persona")
    business = Business(kind=kind, business_type=business_type, language=body.language)
    db.add(business)
    db.flush()
    if body.persona:
        _engine("personas").seed(db, business, body.persona)
    elif body.profile is not None:
        db.add(InputSet(business_id=business.id, version=1, source="owner", data=body.profile))
    mandate.rules(db, business.id)  # the defaults, written once
    db.commit()
    return {"id": business.id}


class ProfileIn(BaseModel):
    """What the person may change about themselves; fields left out stay as they are."""

    salary: int | None = Field(default=None, ge=0, le=10_000_000_000)
    name: str | None = Field(default=None, max_length=80)


@router.patch("/workspaces/{workspace_id}/profile")
def update_profile(workspace_id: str, body: ProfileIn, db: Db) -> dict:
    """Merge the changes into the profile as a new input version: `{profile}`."""
    business = db.get(Business, workspace_id)
    if business is None or business.kind not in ("personal", "business"):
        raise HTTPException(404, "no such workspace")
    latest = db.scalars(
        select(InputSet)
        .where(InputSet.business_id == business.id)
        .order_by(InputSet.version.desc())
        .limit(1)
    ).first()
    data = dict(latest.data) if latest else {}
    data.update(body.model_dump(exclude_none=True))
    version = (latest.version if latest else 0) + 1
    db.add(InputSet(business_id=business.id, version=version, source="owner", data=data))
    db.commit()
    return {"profile": data}


def offer_view(offer: Offer) -> dict:
    return {
        "id": offer.id,
        "kind": offer.kind,
        "bank": offer.bank,
        "name": offer.name,
        "rate": offer.rate,
        "term_months": offer.term_months,
        "min_amount": offer.min_amount,
        "max_amount": offer.max_amount,
        "flexible": offer.flexible,
        "capitalised": offer.capitalised,
        "url": offer.url,
        "as_of": offer.as_of.isoformat() if offer.as_of else None,
        "source": offer.source,
        "fact_id": offer.fact_id,
        "run_id": offer.run_id,
        "note": offer.note,
    }


@router.get("/workspaces/{workspace_id}")
def get_workspace(workspace_id: str, db: Db, lang: str | None = None) -> dict:
    """Everything the workspace screen shows: the analysis (from `app.money.view.overview`),
    the practice bank, the market offers, the proposals, the actions and the mandate."""
    business = _workspace(db, workspace_id)
    language = normal(lang, normal(business.language))
    runner.recover(db, business.id)
    out = dict(_engine("view").overview(db, business, language))
    review = runs.latest_run(db, business.id, "review")
    offers = db.scalars(select(Offer).where(Offer.business_id == business.id).order_by(Offer.id))
    out.update(
        {
            "id": business.id,
            "kind": business.kind,
            "language": business.language,
            "accounts": [
                {**a, "name": known(a["name"], language)} for a in bank.accounts(db, business.id)
            ],
            # Standing instructions and stopped subscriptions in the practice bank.
            "bank": {
                "rules": bank.rules(db, business.id),
                "cancelled": bank.cancelled(db, business.id),
            },
            "offers": [offer_view(o) for o in offers],
            "investments": [o.view(language) for o in load_investments().options],
            "proposals": proposals.list(db, business.id, language),
            "actions": runner.views(db, business.id, language),
            "mandate": mandate.rules(db, business.id),
            "run": runs.run_view(review) if review else None,
        }
    )
    db.commit()
    return out


# ---------------------------------------------------------------- ledger


@router.post("/workspaces/{workspace_id}/statement")
def upload_statement(workspace_id: str, file: UploadFile, db: Db) -> dict:
    """A bank statement (CSV, XLSX or PDF) into the ledger: `{added, skipped, from, to}`."""
    business = _workspace(db, workspace_id)
    ingest = _engine("ingest")
    content = file.file.read(MAX_STATEMENT + 1)
    if len(content) > MAX_STATEMENT:
        raise HTTPException(413, "at most 10 MB")
    if not content:
        raise HTTPException(400, "the file is empty")
    try:
        rows = ingest.parse_statement(file.filename or "statement", content)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    result = ingest.store(db, business, rows, "statement")
    # Shops and companies the rules do not know: the model names their category.
    result["sorted_by_model"] = ingest.sort_unknown(db, business, normal(business.language))
    bank.sync_card(db, business)  # a workspace without a card gets one at the closing balance
    db.commit()
    return result


@router.get("/workspaces/{workspace_id}/transactions")
def list_transactions(
    workspace_id: str,
    db: Db,
    limit: int = 50,
    offset: int = 0,
    category: str | None = None,
    q: str | None = None,
) -> dict:
    business = _workspace(db, workspace_id)
    return _engine("view").transactions(
        db, business.id, max(1, min(limit, 500)), max(0, offset), category or None, q or None
    )


class TxnPatch(BaseModel):
    category: str | None = Field(None, min_length=1, max_length=32)
    lane: Literal["personal", "business"] | None = None
    # The same answer for every row with this counterparty in the same direction.
    same_payer: bool = False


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


def _categories(kind: str) -> dict | None:
    """The fixed categories a workspace of this kind may use (id -> record), if loaded."""
    try:
        rules = importlib.import_module("app.money.rules").load_categories()
    except (ImportError, AttributeError, OSError, ValueError):
        return None
    allowed = set(rules.ids(kind))
    return {key: value for key, value in rules.by_id().items() if key in allowed}


@router.patch("/workspaces/{workspace_id}/transactions/{txn_id}")
def patch_transaction(workspace_id: str, txn_id: int, body: TxnPatch, db: Db) -> dict:
    """The user says what a ledger row is: its category and whose money it is. The row then
    counts as checked."""
    business = _workspace(db, workspace_id)
    txn = db.get(Txn, txn_id)
    if txn is None or txn.business_id != business.id:
        raise HTTPException(404, "no such transaction")
    rows = [txn]
    if body.same_payer and txn.counterparty:
        rows = list(
            db.scalars(
                select(Txn).where(
                    Txn.business_id == business.id,
                    Txn.counterparty == txn.counterparty,
                    Txn.direction == txn.direction,
                )
            )
        )
    tax_class = None
    if body.category is not None:
        known = _categories(business.kind)
        if known is not None:
            if body.category not in known:
                raise HTTPException(422, f"unknown category: {body.category}")
            tax_class = known[body.category].tax_class
    for row in rows:
        if body.category is not None:
            if tax_class is not None:
                row.tax_class = None if tax_class == "none" else tax_class
            row.category = body.category
        if body.lane is not None:
            row.lane = body.lane
        if body.category is not None or body.lane is not None:
            row.confidence = 1.0
            row.needs_review = False
    db.flush()
    if body.category is not None:
        _drop_stale_rent(db, business)
    db.commit()
    return {"txn": txn_view(txn), "changed": len(rows)}


def _drop_stale_rent(db: Session, business: Business) -> None:
    """The user said the money is not rent: a waiting proposal to declare rent no longer holds."""
    rent_left = db.scalars(
        select(Txn.id)
        .where(
            Txn.business_id == business.id,
            Txn.direction == "in",
            (Txn.category == "rent_income") | (Txn.tax_class == "rent"),
        )
        .limit(1)
    ).first()
    if rent_left is not None:
        return
    for item in db.scalars(
        select(proposals.Proposal).where(
            proposals.Proposal.business_id == business.id,
            proposals.Proposal.kind == "rent_declaration",
            proposals.Proposal.status == "proposed",
        )
    ):
        proposals.set_status(db, item, "declined")


# ---------------------------------------------------------------- proposals and actions


class ApproveIn(BaseModel):
    # Another amount than the one proposed, for the actions that allow it.
    amount: int | None = Field(None, gt=0)


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/approve")
def approve_proposal(
    workspace_id: str,
    proposal_id: int,
    db: Db,
    body: ApproveIn | None = None,
    lang: str | None = None,
) -> dict:
    """The user's yes. The action starts at once and is followed on the event stream:
    action.started, action.step ..., bank.updated, action.finished, proposal.updated.
    409 when the proposal was already decided or the mandate forbids this kind of action."""
    business = _workspace(db, workspace_id)
    language = normal(lang, normal(business.language))
    try:
        proposal = proposals.require(db, business.id, proposal_id)
        proposals.ensure_waiting(proposal)
        if body is not None and body.amount is not None:
            proposals.edit_amount(db, business, proposal, body.amount)
        action = proposal.action
        decision = mandate.decide(db, business.id, action["type"], registry.amount_of(action))
        if decision == "blocked":
            raise ActionError(
                "Ruxsatnomangiz bu turdagi amalni taqiqlaydi. Uni sozlamalarda o'zgartirishingiz "
                "mumkin.",
                "Ваши разрешения запрещают действия такого вида. Это можно изменить в настройках.",
                "Your mandate does not allow this kind of action. You can change that in the "
                "settings.",
            )
        entry = runner.start(
            db, business, proposal, action, "user", proposals.snapshot(proposal), language
        )
    except ActionError as error:
        db.rollback()
        raise _refused(error, language) from error
    except proposals.NotReady as error:
        db.rollback()
        raise HTTPException(503, f"the money engine is not ready: {error}") from error
    return {
        "action": runner.view(entry, language),
        "proposal": proposals.view(proposal, language),
    }


@router.post("/workspaces/{workspace_id}/proposals/{proposal_id}/decline")
def decline_proposal(workspace_id: str, proposal_id: int, db: Db, lang: str | None = None) -> dict:
    business = _workspace(db, workspace_id)
    try:
        proposal = proposals.decline(db, business, proposal_id)
    except ActionError as error:
        raise _refused(error, normal(lang, normal(business.language))) from error
    db.commit()
    return {"proposal": proposals.view(proposal)}


@router.post("/workspaces/{workspace_id}/actions/{action_id}/undo")
def undo_action(workspace_id: str, action_id: int, db: Db, lang: str | None = None) -> dict:
    """Take a finished action back, within 15 minutes of it. 409 when it cannot be."""
    business = _workspace(db, workspace_id)
    language = normal(lang, normal(business.language))
    try:
        entry = runner.undo(db, business, action_id, language)
    except ActionError as error:
        raise _refused(error, language) from error
    return {"action": runner.view(entry, language), "accounts": bank.accounts(db, business.id)}


# ---------------------------------------------------------------- mandate


class MandateRule(BaseModel):
    action_type: str
    tier: Literal["auto", "ask", "never"]
    limit: int = Field(0, ge=0)


class MandateIn(BaseModel):
    rules: list[MandateRule]


@router.put("/workspaces/{workspace_id}/mandate")
def put_mandate(workspace_id: str, body: MandateIn, db: Db) -> dict:
    """Change what Centrix may do on its own. Rules not named stay as they are; the proposals
    still waiting show their new tier."""
    business = _workspace(db, workspace_id)
    try:
        rules = mandate.set_rules(db, business.id, [rule.model_dump() for rule in body.rules])
    except ValueError as error:
        db.rollback()
        raise HTTPException(422, str(error)) from error
    proposals.retier(db, business.id)
    db.commit()
    return {"mandate": rules, "proposals": proposals.list(db, business.id)}


# ---------------------------------------------------------------- files


@router.get("/workspaces/{workspace_id}/packs/{name}")
def download_pack(workspace_id: str, name: str, db: Db) -> FileResponse:
    """A data pack an action prepared (the receipt's `download.path`)."""
    business = _workspace(db, workspace_id)
    path = pack_path(business.id, name)
    if path is None:
        raise HTTPException(404, "no such file")
    return FileResponse(path, media_type=XLSX, filename=name)


@router.get("/money/samples")
def sample_statements(lang: Lang = "uz") -> dict:
    """Statements a visitor can download and upload back: `{samples: [{name, url, ...}]}`."""
    personas = _engine("personas")
    return {
        "samples": [
            {
                "name": f"{item['title']} ({item['format'].upper()})",
                "url": f"/api/money/samples/{item['filename']}",
                "persona": item["persona"],
                "kind": item["kind"],
                "format": item["format"],
            }
            for item in personas.samples(lang)
        ]
    }


@router.get("/money/samples/{filename}")
def sample_statement(filename: str) -> FileResponse:
    personas = _engine("personas")
    found = next((item for item in personas.samples() if item["filename"] == filename), None)
    if found is None:
        raise HTTPException(404, "no such file")
    media = XLSX if found["format"] == "xlsx" else "text/csv; charset=utf-8"
    return FileResponse(found["path"], media_type=media, filename=found["filename"])
