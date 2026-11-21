"""Events for the browser.

Every change to a business is written to the `event` table. The browser reads
them as a stream and can reconnect at any point by giving the last id it saw,
so nothing is lost and a finished run can be replayed.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import db as database
from app.db import Event

POLL_SECONDS = 0.3


def publish(db: Session, business_id: str, type: str, payload: dict | None = None) -> Event:
    """Queue an event in the caller's transaction; it is visible after commit."""
    event = Event(business_id=business_id, type=type, payload=payload or {})
    db.add(event)
    db.flush()
    return event


def events_after(db: Session, business_id: str, last_id: int, limit: int = 200) -> list[Event]:
    return list(
        db.scalars(
            select(Event)
            .where(Event.business_id == business_id, Event.id > last_id)
            .order_by(Event.id)
            .limit(limit)
        )
    )


def _read(business_id: str, last_id: int) -> list[Event]:
    with database.session() as db:
        return events_after(db, business_id, last_id)


async def stream(business_id: str, last_id: int = 0) -> AsyncIterator[dict]:
    """Server-sent events for one business, starting after `last_id`."""
    while True:
        events = await asyncio.to_thread(_read, business_id, last_id)
        for event in events:
            last_id = event.id
            yield {
                "id": str(event.id),
                "event": event.type,
                "data": json.dumps(event.payload, ensure_ascii=False),
            }
        if not events:
            await asyncio.sleep(POLL_SECONDS)
