"""Recordings of real runs, and their replay ("See an example").

A real AI run of the worked example (Dilnoza's café in Chilonzor) was recorded once per
language: every step and activity line it sent to the research screen, with its real
timing, and the tool calls that changed the plan (the market statistics, the facts it took
from web pages, the sections it saved). `scripts/record_run.py` makes them.

When a business is exactly the worked example (same type, place, spot and inputs), its plan
run replays the recording through the same pipeline as a live run: the same events reach
the screen at the recorded pace (idle gaps capped), and the same tools save the same facts
and sections, through the same number checker. Whatever the checker would no longer accept
(the calculators changed since the recording) is written from the calculations instead,
like any run that stops early. The run is marked as a replay (`detail` starts with
"replay="), and the research screen says so with a small chip.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import UTC
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.runs import RunLog
from app.agent.tools import ToolContext, call_tool
from app.db import AgentRun, Business, Event, Fact, ToolCall
from app.lang import normal
from app.services import businesses, plans

log_ = logging.getLogger(__name__)

RECORDINGS_DIR = Path(__file__).resolve().parent / "recordings"
GAP_CAP_SECONDS = 4.0  # a replay never sits idle longer than this
REPLAY_PREFIX = "replay="
# Events of a run the recording keeps (what the runner said); the rest is re-created by tools.
SAID = ("run.step", "run.activity")
# Tools that change the plan; replayed through `call_tool` with the recorded arguments.
REPLAYED_TOOLS = ("market_snapshot", "save_section")
# Inputs that change from day to day without changing the business.
_VOLATILE = ("on_date",)


def fingerprint(db: Session, business: Business) -> str:
    """What makes a business the same business for a recording: type, place, spot, inputs."""
    inputs = json.loads(json.dumps(businesses.view(db, business)["inputs"]))
    for key in _VOLATILE:
        inputs.get("assumptions", {}).pop(key, None)
    data = {
        "type": business.business_type,
        "stage": business.stage,
        "region": business.region,
        "district": business.district,
        "description": business.description,
        "point": None
        if business.lat is None or business.lon is None
        else [round(business.lat, 4), round(business.lon, 4)],
        "inputs": inputs,
    }
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


@lru_cache(maxsize=8)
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
    """The recording for this business in this language, or None. Returns (name, recording)."""
    print_ = fingerprint(db, business)
    for path, recording in recordings(folder):
        meta = recording.get("meta", {})
        if meta.get("fingerprint") == print_ and meta.get("lang") == normal(lang):
            return path.stem, recording
    return None


def is_replay(run: AgentRun) -> bool:
    return (run.detail or "").startswith(REPLAY_PREFIX)


# ---------------------------------------------------------------- recording


def _seconds(when, start) -> float:
    return max(0.0, (when.replace(tzinfo=UTC) - start.replace(tzinfo=UTC)).total_seconds())


def export(db: Session, run_id: int) -> dict:
    """A finished run as a recording: what it said and what it saved, with real timing."""
    run = db.get(AgentRun, run_id)
    business = db.get(Business, run.business_id)
    events = list(
        db.scalars(select(Event).where(Event.business_id == run.business_id).order_by(Event.id))
    )
    ours = [e for e in events if e.payload.get("run_id") == run.id]
    first = next(e for e in ours if e.type == "run.started")
    last = next(e for e in reversed(ours) if e.type == "run.finished")
    start = first.created_at
    items: list[tuple[float, int, dict]] = []
    for event in ours:
        if event.type in SAID:
            payload = {k: v for k, v in event.payload.items() if k != "run_id"}
            items.append(
                (
                    _seconds(event.created_at, start),
                    event.id,
                    {"do": "say", "type": event.type, **payload},
                )
            )
    calls = list(
        db.scalars(select(ToolCall).where(ToolCall.run_id == run.id).order_by(ToolCall.id))
    )
    for call in calls:
        at = _seconds(call.created_at, start)
        if call.name in REPLAYED_TOOLS and call.ok:
            items.append(
                (at, 10**9 + call.id, {"do": "tool", "name": call.name, "args": call.input})
            )
        elif call.name == "record_fact" and call.ok and call.output.get("recorded"):
            fact = db.get(Fact, call.output.get("id"))
            if fact is not None:
                items.append(
                    (
                        at,
                        10**9 + call.id,
                        {
                            "do": "fact",
                            "label": fact.label,
                            "value": fact.value,
                            "unit": fact.unit,
                            "source_url": fact.source_url,
                            "source_title": fact.source_title,
                            "quote": fact.quote,
                        },
                    )
                )
    items.sort(key=lambda item: (item[0], item[1]))
    finished = last.payload
    return {
        "meta": {
            "fingerprint": fingerprint(db, business),
            "lang": normal(run.language),
            "business_type": business.business_type,
            "recorded_at": run.started_at.replace(tzinfo=None).isoformat(timespec="seconds") + "Z",
            "mode": run.mode,
            "status": finished.get("status"),
            "seconds": finished.get("seconds"),
            "detail": run.detail,
        },
        "timeline": [{"t": round(at, 2), **item} for at, _, item in items],
    }


# ---------------------------------------------------------------- replay


def _pause(seconds: float) -> None:
    time.sleep(seconds)


def replay(log: RunLog, ctx: ToolContext, name: str, recording: dict, cap: float | None = None):
    """Play a recording as this run: the same lines at the recorded pace, the same saves."""
    from app.agent.compat import _fill_from_calculators
    from app.agent.notes import _missing_sections

    cap = GAP_CAP_SECONDS if cap is None else cap
    before = 0.0
    for item in recording.get("timeline", []):
        gap = float(item.get("t", before)) - before
        before = float(item.get("t", before))
        if gap > 0 and cap > 0:
            _pause(min(gap, cap))
        what = item.get("do")
        if what == "say":
            payload = {k: v for k, v in item.items() if k not in ("t", "do", "type")}
            if item.get("type") == "run.step":
                log.step(payload.get("step", ""))
            else:
                log.activity(
                    payload.pop("kind", "note"),
                    payload.pop("text", ""),
                    payload.pop("url", None),
                    payload.pop("topic", None),
                    **payload,
                )
        elif what == "tool":
            call_tool(ctx, item["name"], item.get("args") or {})
        elif what == "fact":
            try:
                plans.record_fact(
                    ctx.db,
                    ctx.business,
                    label=item["label"],
                    value=float(item["value"]),
                    unit=item.get("unit"),
                    source_url=item["source_url"],
                    source_title=item.get("source_title", ""),
                    quote=item.get("quote", ""),
                )
                ctx.db.commit()
            except ValueError:
                ctx.db.rollback()
    missing = _missing_sections(ctx)
    if missing:
        log.step("write")
        _fill_from_calculators(log, ctx, missing)
        missing = _missing_sections(ctx)
    log.step("check")
    detail = f"{REPLAY_PREFIX}{name} of: {recording.get('meta', {}).get('detail', '')}"
    log.finish("failed" if missing else "done", detail)
