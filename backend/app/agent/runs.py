"""Agent runs: starting one, telling the browser what it is doing, and finishing it.

A run writes the plan for a business. The runners do the same job through the
same tools and the same events:

- the AI runner `compat` (any OpenAI-compatible chat-completions API), used when
  APP_LLM_BASE_URL and APP_LLM_API_KEY are set. Its runs store `mode == "ai"`
  and their `detail` starts with `runner=compat`.
- the example runner, which fills the plan from the calculators with fixed
  sentences and no AI. It is always labelled as an example in the interface.
"""

from __future__ import annotations

import logging
import threading
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import db as database
from app.config import get_settings
from app.db import AgentRun, Business, ChatMessage
from app.events import publish
from app.lang import LANGS, pick

# The visible checklist, in the first person.
STEPS = {
    "read": ("Raqamlaringizni o'rganyapman", "Изучаю ваши цифры", "Going through your numbers"),
    "market": (
        "Bozor va raqobatchilarni o'rganyapman",
        "Изучаю рынок и конкурентов",
        "Looking at the market and your competitors",
    ),
    "write": ("Biznes-rejani yozyapman", "Пишу бизнес-план", "Writing your business plan"),
    "check": ("Har bir raqamni tekshiryapman", "Проверяю каждую цифру", "Checking every number"),
}


# A review of someone's money (personal or a running business): the same checklist idea.
REVIEW_STEPS = {
    "read": ("Ko'chirmangizni o'qiyapman", "Читаю вашу выписку", "Reading your statement"),
    "sort": ("To'lovlarni saralayapman", "Раскладываю платежи", "Sorting the payments"),
    "research": (
        "Banklarning bugungi takliflarini tekshiryapman",
        "Сверяю сегодняшние предложения банков",
        "Checking what banks offer today",
    ),
    "calc": ("Hisob-kitob qilyapman", "Считаю", "Running the numbers"),
    "propose": ("Takliflar tayyorlayapman", "Готовлю предложения", "Preparing my proposals"),
}
STEPS_BY_KIND = {"review": REVIEW_STEPS}


def steps_for(kind: str) -> dict:
    return STEPS_BY_KIND.get(kind, STEPS)


def step_label(step: str, lang: str, kind: str = "plan") -> str:
    return pick(lang, *steps_for(kind)[step])


def compat_configured() -> bool:
    """An OpenAI-compatible provider is set up: an address and a key."""
    settings = get_settings()
    return bool(settings.llm_base_url and settings.llm_api_key)


def ai_available() -> bool:
    return get_settings().agent_mode != "example" and compat_configured()


class RunLog:
    """What a runner uses to report progress; every call becomes a browser event."""

    def __init__(self, db: Session, run: AgentRun):
        self.db = db
        self.run = run
        self.steps = steps_for(run.kind)
        self._step: str | None = None

    def _publish(self, type: str, payload: dict) -> None:
        publish(self.db, self.run.business_id, type, {"run_id": self.run.id, **payload})
        self.db.commit()

    def started(self) -> None:
        lang = self.run.language
        self._publish(
            "run.started",
            {
                "kind": self.run.kind,
                "mode": self.run.mode,
                # The language the run's lines are written in: the screen may be in another.
                "lang": lang,
                "replay": (self.run.detail or "").startswith("replay="),
                "steps": [
                    {"id": step, "label": pick(lang, *words)} for step, words in self.steps.items()
                ],
            },
        )

    def step(self, step: str) -> None:
        """Move the checklist to `step`; earlier steps are marked done."""
        if step == self._step or step not in self.steps:
            return
        order = list(self.steps)
        if self._step and order.index(step) < order.index(self._step):
            return  # the checklist only moves forward
        self._step = step
        self._publish("run.step", {"step": step})

    def activity(
        self,
        kind: str,
        text: str,
        url: str | None = None,
        topic: str | None = None,
        **detail,
    ) -> None:
        """One line of what is happening now. kind: search | read | calc | write | note.

        `topic` (optional) tells the research screen which chapter a line belongs to when
        the kind alone does not say it; today only "site" (the owner's spot on the map).
        `detail` adds the real content of the step for the research screen (see
        `app.agent.narrate`): phase, query, results, domain, title, excerpt, figures, fact,
        tool, section... Lines without them keep the earlier shape exactly.
        """
        payload: dict = {"kind": kind, "text": text[:400], "url": url}
        if topic:
            payload["topic"] = topic
        payload.update({k: v for k, v in detail.items() if v is not None})
        self._publish("run.activity", payload)

    def session(self, session_id: str) -> None:
        self.run.session_id = session_id
        self.db.commit()

    def finish(self, status: str, detail: str = "", cost_cents: int | None = None) -> None:
        self.run.status = status
        self.run.detail = detail[:2000]
        self.run.cost_cents = cost_cents
        self.run.finished_at = datetime.now(UTC)
        self.db.commit()
        seconds = (self.run.finished_at - self.run.started_at.replace(tzinfo=UTC)).total_seconds()
        self._publish(
            "run.finished",
            {
                "kind": self.run.kind,
                "mode": self.run.mode,
                "status": status,
                "detail": self.run.detail,
                "cost_usd": None if cost_cents is None else cost_cents / 100,
                "seconds": round(seconds, 1),
            },
        )


INTERRUPTED = "interrupted: the server restarted during this run"


def close_interrupted(db: Session) -> int:
    """Close the runs a process that is gone left "running" (the server restarted mid-run).

    Each is marked stopped and its screen is told, so no screen keeps waiting on a run nobody
    is doing. Called once, when the server starts and before it accepts any run.
    """
    runs = list(db.scalars(select(AgentRun).where(AgentRun.status == "running")))
    for run in runs:
        RunLog(db, run).finish("stopped", INTERRUPTED)
    return len(runs)


def run_view(run: AgentRun) -> dict:
    return {
        "id": run.id,
        "kind": run.kind,
        "mode": run.mode,
        "status": run.status,
        "language": run.language,
        "detail": run.detail,
        # A replay of a recorded real run (the worked example), see app.agent.recording.
        "replay": (run.detail or "").startswith("replay="),
        "cost_usd": None if run.cost_cents is None else run.cost_cents / 100,
        "started_at": run.started_at.replace(tzinfo=None).isoformat(timespec="seconds") + "Z",
    }


def active_run(db: Session, business_id: str, kind: str) -> AgentRun | None:
    return db.scalars(
        select(AgentRun)
        .where(
            AgentRun.business_id == business_id,
            AgentRun.kind == kind,
            AgentRun.status == "running",
        )
        .order_by(AgentRun.id.desc())
        .limit(1)
    ).first()


def latest_run(
    db: Session, business_id: str, kind: str, with_session: bool = False
) -> AgentRun | None:
    query = select(AgentRun).where(AgentRun.business_id == business_id, AgentRun.kind == kind)
    if with_session:
        query = query.where(AgentRun.session_id.is_not(None))
    return db.scalars(query.order_by(AgentRun.id.desc()).limit(1)).first()


def execute(run_id: int) -> None:
    """Do the work of a run. Called in a background thread (or directly in tests)."""
    # Imported here: the runners import this module for RunLog.
    from app.agent import compat, recording, scripted
    from app.agent.tools import ToolContext

    with database.session() as db:
        run = db.get(AgentRun, run_id)
        business = db.get(Business, run.business_id)
        log = RunLog(db, run)
        ctx = ToolContext(db=db, business=business, lang=run.language, run_id=run.id)
        try:
            log.started()
            if run.kind == "plan":
                relabel_site_facts(db, business, run.language)
            if run.kind == "review":
                from app.agent import review_plain, review_replay

                review_plain.CURRENT.run_id = run.id
                if review_replay.is_replay(run) and (
                    found := review_replay.find(db, business, run.language)
                ):
                    review_replay.replay(log, ctx, *found)
                elif run.mode == "ai":
                    from app.agent import review

                    review.run_review(log, ctx)
                else:
                    from app.agent import review_plain

                    review_plain.run_review(log, ctx)
            elif run.kind == "chat":
                question = db.scalars(
                    select(ChatMessage)
                    .where(ChatMessage.business_id == business.id, ChatMessage.role == "user")
                    .order_by(ChatMessage.id.desc())
                    .limit(1)
                ).one()
                compat.run_chat(log, ctx, question.text)
            elif recording.is_replay(run) and (found := recording.find(db, business, run.language)):
                recording.replay(log, ctx, *found)
            elif run.mode == "ai":
                compat.run_plan(log, ctx)
            else:
                scripted.run_plan(log, ctx)
        except Exception as error:  # noqa: BLE001 - a run must always end with an event
            db.rollback()
            log.finish("failed", f"{type(error).__name__}: {error}")
        finally:
            if run.kind == "review":
                from app.agent import review_plain

                review_plain.CURRENT.run_id = None
                review_plain.done_with(run.id)


def relabel_site_facts(db: Session, business: Business, lang: str) -> None:
    """The plan is written in the run's language: so are the map's figures it quotes."""
    from app.services import site as site_service

    try:
        out = site_service.site_analysis(db, business, None, lang, record=False)
        if out.get("point") and out.get("competitors") and out.get("residents"):
            site_service.record_site(db, business, out, lang, relabel=True)
    except Exception:  # the labels are a nicety; the run must go on
        db.rollback()
        logging.getLogger(__name__).exception("could not relabel the site facts")


def start_plan_run(
    db: Session,
    business: Business,
    lang: str | None = None,
    background: bool = True,
    replay: bool | None = None,
) -> AgentRun:
    """Start writing the plan. If a run is already going, that run is returned.

    The worked example, unchanged, replays a recorded real run (app.agent.recording)
    unless `replay` is False; True asks for it explicitly (it still needs a recording).
    """
    from app.agent import recording

    running = active_run(db, business.id, "plan")
    if running:
        return running
    language = lang if lang in LANGS else business.language
    found = recording.find(db, business, language) if replay is not False else None
    run = AgentRun(
        business_id=business.id,
        kind="plan",
        mode="ai" if found or ai_available() else "example",
        language=language,
        detail=f"{recording.REPLAY_PREFIX}{found[0]}" if found else "",
    )
    db.add(run)
    db.commit()
    if background and get_settings().run_in_background:
        threading.Thread(target=execute, args=(run.id,), daemon=True).start()
    else:
        execute(run.id)
        db.refresh(run)
    return run


def start_review_run(
    db: Session,
    business: Business,
    lang: str | None = None,
    background: bool = True,
    plain: bool = False,
    replay: bool | None = None,
) -> AgentRun:
    """Start a review of a workspace's money. If one is already going, that run is returned.

    With the AI set up the agent researches live; otherwise (or with `plain`) the same
    review is made from the calculators, the rules and the dated products file.

    The first review of an unchanged sample persona replays a recorded real review
    (app.agent.review_replay) unless `replay` is False; True asks for the recording on a
    later review too (it still needs one).
    """
    from app.agent import review_replay

    running = active_run(db, business.id, "review")
    if running:
        return running
    language = lang if lang in LANGS else business.language
    found = None
    if not plain and replay is not False:
        first = latest_run(db, business.id, "review") is None
        if replay or first:
            found = review_replay.find(db, business, language)
    run = AgentRun(
        business_id=business.id,
        kind="review",
        mode="ai" if found or (ai_available() and not plain) else "example",
        language=language,
        detail=f"{review_replay.REPLAY_PREFIX}{found[0]}" if found else "",
    )
    db.add(run)
    db.commit()
    if background and get_settings().run_in_background:
        threading.Thread(target=execute, args=(run.id,), daemon=True).start()
    else:
        execute(run.id)
        db.refresh(run)
    return run


class ChatUnavailable(Exception):
    """The adviser chat needs the AI; without a key it is switched off."""


def start_chat_run(
    db: Session,
    business: Business,
    text: str,
    background: bool = True,
    lang: str | None = None,
) -> AgentRun:
    """Hand one message from the owner to the adviser."""
    if not ai_available():
        raise ChatUnavailable
    message = ChatMessage(business_id=business.id, role="user", text=text.strip())
    db.add(message)
    db.flush()
    publish(
        db,
        business.id,
        "chat.message",
        {"id": message.id, "role": "user", "text": message.text, "unverified": []},
    )
    run = AgentRun(
        business_id=business.id,
        kind="chat",
        mode="ai",
        language=lang if lang in LANGS else business.language,
    )
    db.add(run)
    db.commit()
    if background and get_settings().run_in_background:
        threading.Thread(target=execute, args=(run.id,), daemon=True).start()
    else:
        execute(run.id)
        db.refresh(run)
    return run


def chat_history(db: Session, business_id: str) -> list[dict]:
    rows = db.scalars(
        select(ChatMessage).where(ChatMessage.business_id == business_id).order_by(ChatMessage.id)
    )
    return [{"id": m.id, "role": m.role, "text": m.text, "unverified": m.unverified} for m in rows]
