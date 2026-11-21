"""Centrix's voice over HTTP: whether it is on, one spoken line as a WAV file, and the start
form filled in from what the owner said."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from app import voice
from app.agent import extract

router = APIRouter(prefix="/api")

MAX_CHARS = 400  # one line on the research screen, or the start of a chat answer
RATE_LIMIT = 120  # lines per minute for this process: a replay says about 75 in 3 minutes
_recent: deque[float] = deque()
_recent_lock = threading.Lock()


Mood = Literal[
    "idle", "listen", "search", "read", "think", "count", "write", "happy", "celebrate", "sleep"
]


class Line(BaseModel):
    text: str = ""
    lang: Literal["uz", "ru", "en"] = "uz"
    # Centrix's mood on screen: it sets the tone (app/voice.py MOOD_STYLE).
    mood: Mood = "listen"


def _allow() -> bool:
    now = time.monotonic()
    with _recent_lock:
        while _recent and now - _recent[0] > 60:
            _recent.popleft()
        if len(_recent) >= RATE_LIMIT:
            return False
        _recent.append(now)
        return True


@router.get("/meta/voice")
def voice_meta() -> dict:
    """Whether Centrix can speak, and in which of our languages. Off without a key."""
    languages = voice.languages() if voice.available() else []
    return {"available": bool(languages), "languages": languages}


@router.post("/voice")
def speak(body: Line) -> FileResponse:
    text = voice.normal_text(body.text, body.lang)
    if not text:
        raise HTTPException(400, "nothing to say")
    if len(text) > MAX_CHARS:
        raise HTTPException(400, f"at most {MAX_CHARS} characters")
    if not voice.available():
        raise HTTPException(503, "voice unavailable")
    if not _allow():
        raise HTTPException(429, "too many lines, try again in a minute")
    try:
        path = voice.speak(text, body.lang, body.mood)
    except voice.VoiceUnavailable:
        raise HTTPException(503, "voice unavailable") from None
    # A line's file never changes (its name is the hash of what it says and how).
    return FileResponse(
        path,
        media_type="audio/wav",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


MAX_AUDIO = 10 * 1024 * 1024  # 10 MB: about ten minutes of WebM/Opus, far past the 60 s cap
INTAKE_LIMIT = 20  # recordings per minute for this process
_heard: deque[float] = deque()


def _allow_intake() -> bool:
    now = time.monotonic()
    with _recent_lock:
        while _heard and now - _heard[0] > 60:
            _heard.popleft()
        if len(_heard) >= INTAKE_LIMIT:
            return False
        _heard.append(now)
        return True


@router.post("/voice/intake")
async def voice_intake(
    request: Request,
    lang: Literal["uz", "ru", "en"] = "uz",
    stt: Literal["uz", "ru", "en", "auto"] = Query("auto"),
) -> JSONResponse:
    """The owner's recording (the request body, e.g. audio/webm) as start-form fields.

    `lang` is the screen's language (Centrix answers in it); `stt` the language to hear, or
    auto. Answers {transcript, language, fields, heard, say}; 422 with a `say` when nothing
    usable was heard.
    """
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
    text = extract.clean_transcript(heard["text"])
    try:
        out = await run_in_threadpool(extract.extract_intake, text, lang)
    except extract.ExtractUnavailable:
        raise HTTPException(503, "the assistant is unavailable") from None
    body = {"transcript": text, "language": heard["language"], **out}
    return JSONResponse(body, status_code=200 if out["fields"] else 422)
