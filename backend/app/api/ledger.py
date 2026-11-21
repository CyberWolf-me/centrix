"""The ledger by voice or text: what was said becomes entries the user confirms.

POST /api/workspaces/{id}/entries        {"text": "..."}      -> what Centrix understood
POST /api/workspaces/{id}/entries/voice  (audio body)         -> the same, from a recording
POST /api/workspaces/{id}/entries/confirm {"entries": [...]}  -> saved rows
POST /api/workspaces/{id}/ask            {"text": "..."}      -> a checked answer

Nothing is saved until the user confirms. A question in what was said comes back as
`question`; the screen sends it to the chat.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import voice
from app.api.voice import MAX_AUDIO, _allow_intake
from app.db import Business, get_db
from app.ledger import entries
from app.money import ask

router = APIRouter(prefix="/api")
Db = Annotated[Session, Depends(get_db)]
Lang = Literal["uz", "ru", "en"]


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=entries.MAX_TEXT)


class ConfirmIn(BaseModel):
    entries: list[dict] = Field(min_length=1, max_length=entries.MAX_ENTRIES)


def _workspace(db: Session, workspace_id: str) -> Business:
    business = db.get(Business, workspace_id)
    if business is None or business.kind not in ("personal", "business"):
        raise HTTPException(404, "no such workspace")
    return business


@router.post("/workspaces/{workspace_id}/entries")
async def read_entries(workspace_id: str, body: TextIn, db: Db, lang: Lang = "uz") -> dict:
    business = _workspace(db, workspace_id)
    try:
        return await run_in_threadpool(entries.read, body.text, business.kind, lang)
    except entries.ExtractUnavailable:
        raise HTTPException(503, "the assistant is unavailable") from None


@router.post("/workspaces/{workspace_id}/entries/voice")
async def hear_entries(
    workspace_id: str,
    request: Request,
    db: Db,
    lang: Lang = "uz",
    stt: Literal["uz", "ru", "en", "auto"] = Query("auto"),
) -> dict:
    """A recording (the request body, e.g. audio/webm) as entries to confirm."""
    business = _workspace(db, workspace_id)
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_AUDIO:
        raise HTTPException(413, "at most 10 MB of audio")
    audio = await request.body()
    if len(audio) > MAX_AUDIO:
        raise HTTPException(413, "at most 10 MB of audio")
    if not audio:
        raise HTTPException(400, "no audio")
    if not voice.available() or not _allow_intake():
        raise HTTPException(503, "voice unavailable")
    kind = request.headers.get("content-type", "")
    try:
        heard = await run_in_threadpool(voice.transcribe, audio, kind, stt)
    except voice.VoiceUnavailable:
        raise HTTPException(503, "voice unavailable") from None
    try:
        out = await run_in_threadpool(entries.read, heard["text"], business.kind, lang)
    except entries.ExtractUnavailable:
        raise HTTPException(503, "the assistant is unavailable") from None
    return {**out, "language": heard["language"]}


@router.post("/workspaces/{workspace_id}/entries/confirm")
def confirm_entries(workspace_id: str, body: ConfirmIn, db: Db) -> dict:
    business = _workspace(db, workspace_id)
    saved = entries.confirm(db, business, body.entries)
    if not saved:
        raise HTTPException(422, "nothing to save")
    return {"saved": saved}


class AskIn(BaseModel):
    text: str = Field(min_length=1, max_length=ask.MAX_TEXT)


@router.post("/workspaces/{workspace_id}/ask")
async def ask_centrix(workspace_id: str, body: AskIn, db: Db, lang: Lang = "uz") -> dict:
    """A question about the workspace's money: `{answer, source, question}`."""
    business = _workspace(db, workspace_id)
    if not _allow_intake():
        raise HTTPException(429, "too many requests, wait a minute")
    return await run_in_threadpool(ask.answer, db, business, body.text, lang)
