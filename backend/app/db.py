"""Database tables and session handling (SQLite through SQLAlchemy)."""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import JSON, ForeignKey, Index, String, Text, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


def _now() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    """Unguessable id; a business is opened by its link, there is no login."""
    return secrets.token_urlsafe(12)


class Base(DeclarativeBase):
    pass


class Business(Base):
    __tablename__ = "business"

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    language: Mapped[str] = mapped_column(String(8), default="uz")
    description: Mapped[str] = mapped_column(Text, default="")
    business_type: Mapped[str] = mapped_column(String(40))
    stage: Mapped[str] = mapped_column(String(12), default="new")  # new | existing
    region: Mapped[str | None] = mapped_column(String(80), default=None)
    district: Mapped[str | None] = mapped_column(String(80), default=None)
    lat: Mapped[float | None] = mapped_column(default=None)
    lon: Mapped[float | None] = mapped_column(default=None)
    # A kind of business the owner named ("private clinic"), when business_type is "custom":
    # names, activity, map categories, notes and where each figure comes from
    # (app.rules.profile.CustomType). None for our own types.
    custom_type: Mapped[dict | None] = mapped_column(JSON, default=None)
    # What this workspace is: startup (opening a business: research and a plan), personal
    # (one person's money) or business (a running business's money). See docs/SPEC-money.md.
    kind: Mapped[str] = mapped_column(String(12), default="startup")


class InputSet(Base):
    """One version of everything the owner (or a default) says about the business."""

    __tablename__ = "input_set"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = mapped_column(ForeignKey("business.id", ondelete="CASCADE"))
    version: Mapped[int]
    source: Mapped[str] = mapped_column(String(16))  # defaults | owner | advisor
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    __table_args__ = (
        Index("ix_input_set_business_version", "business_id", "version", unique=True),
    )


class ModelRun(Base):
    """Calculator results for one input version."""

    __tablename__ = "model_run"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = mapped_column(ForeignKey("business.id", ondelete="CASCADE"))
    input_version: Mapped[int]
    results: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    __table_args__ = (Index("ix_model_run_business_version", "business_id", "input_version"),)


class Event(Base):
    """Everything the browser is told about a business, in order."""

    __tablename__ = "event"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("business.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[str] = mapped_column(String(48))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class PlanNarrative(Base):
    """Text written for one plan section (by the AI or the owner), already number-checked."""

    __tablename__ = "plan_narrative"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = mapped_column(ForeignKey("business.id", ondelete="CASCADE"))
    section_id: Mapped[str] = mapped_column(String(24))
    language: Mapped[str] = mapped_column(String(8))
    markdown: Mapped[str] = mapped_column(Text)
    author: Mapped[str] = mapped_column(String(16))  # agent | owner
    # The input version the text was written for; older than the current one means stale.
    input_version: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=_now)

    __table_args__ = (
        Index("ix_plan_narrative_lookup", "business_id", "section_id", "language", "id"),
    )


class Fact(Base):
    """A figure taken from a named source (a web page, a statistics table)."""

    __tablename__ = "fact"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("business.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str] = mapped_column(Text)
    value: Mapped[float]
    unit: Mapped[str | None] = mapped_column(String(24), default=None)
    source_url: Mapped[str] = mapped_column(Text)
    source_title: Mapped[str] = mapped_column(Text, default="")
    quote: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(default=_now)


class AgentRun(Base):
    """One piece of agent work: writing the plan, or answering one chat message."""

    __tablename__ = "agent_run"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("business.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(12))  # plan | chat | review | ask
    mode: Mapped[str] = mapped_column(String(8))  # ai | example (no AI)
    language: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(
        String(12), default="running"
    )  # running|done|failed|stopped
    session_id: Mapped[str | None] = mapped_column(String(64), default=None)
    cost_cents: Mapped[int | None] = mapped_column(default=None)
    detail: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = mapped_column(default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(default=None)


class ToolCall(Base):
    """Every tool the agent used, with what it asked and what it got back."""

    __tablename__ = "tool_call"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("business.id", ondelete="CASCADE"), index=True
    )
    run_id: Mapped[int | None] = mapped_column(default=None)
    name: Mapped[str] = mapped_column(String(40))
    input: Mapped[dict] = mapped_column(JSON)
    output: Mapped[dict] = mapped_column(JSON)
    ok: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)


class ChatMessage(Base):
    __tablename__ = "chat_message"

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("business.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(12))  # user | assistant
    text: Mapped[str] = mapped_column(Text)
    # Numbers in an assistant reply that could not be traced to a calculation.
    unverified: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(default=_now)


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def init_engine(url: str) -> Engine:
    """Create the engine and tables. Safe to call once per process."""
    global _engine, _session_factory
    kwargs: dict = {"connect_args": {"check_same_thread": False}}
    if url in ("sqlite://", "sqlite:///:memory:"):
        kwargs["poolclass"] = StaticPool  # one shared in-memory database (tests)
    else:
        kwargs["connect_args"]["timeout"] = 20  # wait for another writer instead of failing
    _engine = create_engine(url, **kwargs)
    in_memory = "poolclass" in kwargs

    @event.listens_for(_engine, "connect")
    def _configure(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")  # deleting a business deletes its rows
        if not in_memory:
            cursor.execute("PRAGMA journal_mode=WAL")  # readers do not block the writer
        cursor.close()

    _session_factory = sessionmaker(_engine, expire_on_commit=False)
    import app.money.models  # noqa: F401 - registers the money engine's tables on Base

    Base.metadata.create_all(_engine)
    _add_missing_columns(_engine)
    return _engine


# Columns added after a database may already exist: (table, column, SQL type).
_LATER_COLUMNS = (
    ("business", "custom_type", "JSON"),
    ("business", "kind", "VARCHAR(12) DEFAULT 'startup'"),
    ("proposal", "words", "JSON"),
)


def _add_missing_columns(engine: Engine) -> None:
    """create_all makes new tables only: add the columns an older database lacks."""
    with engine.begin() as connection:
        for table, column, kind in _LATER_COLUMNS:
            rows = connection.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
            if rows and column not in {row[1] for row in rows}:
                connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")


def engine_ready() -> bool:
    return _engine is not None


def session() -> Session:
    if _session_factory is None:
        raise RuntimeError("database is not initialised")
    return _session_factory()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    db = session()
    try:
        yield db
    finally:
        db.close()
