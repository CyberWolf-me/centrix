"""Starting a review of a workspace's money and finding the latest one.

POST /api/workspaces/{id}/runs          {lang?, plain?, replay?} -> the run; progress arrives on the
                                         workspace's event stream (/api/businesses/{id}/events)
GET  /api/workspaces/{id}/runs/latest   -> {run}
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent import runs
from app.db import Business, get_db

router = APIRouter(prefix="/api")
Db = Annotated[Session, Depends(get_db)]


class RunIn(BaseModel):
    lang: str | None = None  # the screen's language; the workspace's when not given
    # True: make the review from the calculators and the dated products file, without the AI.
    plain: bool = False
    # The first review of a sample persona replays a recorded real review; False asks
    # for a fresh one, True for the recording on a later review too.
    replay: bool | None = None


def _workspace(db: Session, workspace_id: str) -> Business:
    business = db.get(Business, workspace_id)
    if business is None or business.kind not in ("personal", "business"):
        raise HTTPException(404, "no such workspace")
    return business


@router.post("/workspaces/{workspace_id}/runs", status_code=202)
def start_review(
    workspace_id: str, db: Db, body: RunIn | None = None, lang: str | None = None
) -> dict:
    """Start the review. If one is already going, that run is returned."""
    business = _workspace(db, workspace_id)
    language = (body.lang if body else None) or lang
    plain = bool(body and body.plain)
    replay = body.replay if body else None
    return runs.run_view(runs.start_review_run(db, business, language, plain=plain, replay=replay))


@router.post("/workspaces/{workspace_id}/runs/latest/skip")
def skip_review(workspace_id: str, db: Db) -> dict:
    """Skip the show: the review going now drops its pauses and finishes at once. The work and
    the proposals are the same; only the pacing for the eye is gone."""
    from app.agent import review_plain

    run = runs.latest_run(db, _workspace(db, workspace_id).id, "review")
    if run is not None and run.status == "running":
        review_plain.hurry(run.id)
    return {"run": runs.run_view(run) if run else None}


@router.get("/workspaces/{workspace_id}/runs/latest")
def latest_review(workspace_id: str, db: Db) -> dict:
    run = runs.latest_run(db, _workspace(db, workspace_id).id, "review")
    return {"run": runs.run_view(run) if run else None}
