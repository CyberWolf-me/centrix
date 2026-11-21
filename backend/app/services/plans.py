"""The plan of a business: calculator tables plus checked narrative text."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import AgentRun, Business, Fact, PlanNarrative, ToolCall
from app.events import publish
from app.lang import LANGS
from app.market import place_label
from app.market import places as geo
from app.market import site as site_facts
from app.plan.checker import Allowed, CheckResult, allowed_numbers, check_text
from app.plan.i18n import tr
from app.plan.skeleton import SECTION_IDS, build_sections
from app.services import businesses
from app.services.instant import collect_numbers

LANGUAGES = LANGS


class UnknownSection(Exception):
    pass


class NumbersRejected(Exception):
    """The text quotes numbers that no calculator or source produced."""

    def __init__(self, result: CheckResult):
        super().__init__("numbers not found in the calculations")
        self.result = result


def _facts(db: Session, business_id: str) -> list[Fact]:
    return list(db.scalars(select(Fact).where(Fact.business_id == business_id).order_by(Fact.id)))


def _narratives(db: Session, business_id: str, lang: str) -> dict[str, PlanNarrative]:
    """The newest text of each section."""
    rows = db.scalars(
        select(PlanNarrative)
        .where(PlanNarrative.business_id == business_id, PlanNarrative.language == lang)
        .order_by(PlanNarrative.id)
    )
    return {row.section_id: row for row in rows}


def _view(db: Session, business: Business, lang: str) -> dict:
    """The business view, plus the facts about its spot on the map when one is set."""
    view = businesses.view(db, business)
    view["site"] = site_facts.plan_summary(geo.try_load(), view["business"], lang)
    return view


# Tool calls whose output is not a calculator result.
NOT_CALCULATORS = ("web_search", "read_page", "record_fact", "save_section", "get_plan")


def allowed_for(db: Session, business: Business, lang: str) -> Allowed:
    """The numbers a text about this business may quote right now."""
    view = _view(db, business, lang)
    facts = [(f.value, f.unit) for f in _facts(db, business.id)]
    # What-if results the agent asked the calculators for may be quoted too. Only calculator
    # calls count: web searches and page reads must not push those results out of the window.
    calls = db.scalars(
        select(ToolCall)
        .where(
            ToolCall.business_id == business.id,
            ToolCall.ok,
            ToolCall.name.not_in(NOT_CALCULATORS),
        )
        .order_by(ToolCall.id.desc())
        .limit(40)
    )
    extra = collect_numbers([call.output for call in calls])
    return allowed_numbers(view, build_sections(view, lang), facts, extra, lang)


def _written_without_ai(db: Session, business_id: str) -> bool:
    """True when the newest finished plan run used the example writer (no AI)."""
    run = db.scalars(
        select(AgentRun)
        .where(
            AgentRun.business_id == business_id,
            AgentRun.kind == "plan",
            AgentRun.status != "running",
        )
        .order_by(AgentRun.id.desc())
        .limit(1)
    ).first()
    return run is not None and run.mode == "example"


def plan_view(db: Session, business: Business, lang: str | None = None) -> dict:
    """The whole plan in one language, ready for the web app or the PDF."""
    lang = lang if lang in LANGUAGES else business.language
    view = _view(db, business, lang)
    sections = build_sections(view, lang)
    narratives = _narratives(db, business.id, lang)
    version = view["inputs_version"]
    for section in sections:
        row = narratives.get(section["id"])
        section["narrative"] = (
            {
                "markdown": row.markdown,
                "author": row.author,
                "input_version": row.input_version,
                # Written before the numbers last changed: shown with a warning.
                "stale": row.input_version < version,
            }
            if row
            else None
        )

    names = view["business"]["type_names"] or {}
    place = place_label(business.district, business.region, lang)
    return {
        "text_note": _text_note(db, business.id, lang, sections),
        "business_id": business.id,
        "language": lang,
        "title": tr(lang, "doc.title"),
        "business_type": names.get(lang) or business.business_type,
        "place": place,
        "date": view["inputs"]["assumptions"]["on_date"],
        "inputs_version": version,
        # The text came from fixed templates, not the AI: the document says so.
        "example": _written_without_ai(db, business.id)
        and any(section["narrative"] for section in sections),
        "sections": sections,
        "facts": [
            {
                "label": f.label,
                "value": f.value,
                "unit": f.unit,
                "source_url": f.source_url,
                "source_title": f.source_title,
            }
            for f in _facts(db, business.id)
        ],
    }


def _text_note(db: Session, business_id: str, lang: str, sections: list[dict]) -> str | None:
    """Why the plan has no text in this language, so a PDF never silently comes out bare."""
    if any(section["narrative"] for section in sections):
        return None
    running = db.scalar(
        select(AgentRun.id)
        .where(
            AgentRun.business_id == business_id,
            AgentRun.kind == "plan",
            AgentRun.status == "running",
        )
        .limit(1)
    )
    if running:
        return tr(lang, "doc.text_writing")
    written = db.scalar(
        select(PlanNarrative.language)
        .where(PlanNarrative.business_id == business_id, PlanNarrative.language != lang)
        .order_by(PlanNarrative.id.desc())
        .limit(1)
    )
    if written in LANGS:
        return tr(lang, "doc.text_other_lang", where=tr(lang, f"doc.in_{written}"))
    return None


def save_narrative(
    db: Session,
    business: Business,
    section_id: str,
    markdown: str,
    lang: str | None = None,
    author: str = "agent",
) -> CheckResult:
    """Store the text of a section, but only if every number in it checks out."""
    if section_id not in SECTION_IDS:
        raise UnknownSection(section_id)
    lang = lang if lang in LANGUAGES else business.language
    result = check_text(markdown, allowed_for(db, business, lang))
    if not result.ok:
        publish(
            db,
            business.id,
            "plan.section_rejected",
            {"section": section_id, "problems": [p.raw for p in result.problems]},
        )
        db.commit()
        raise NumbersRejected(result)

    version = businesses.latest_inputs(db, business.id).version
    db.add(
        PlanNarrative(
            business_id=business.id,
            section_id=section_id,
            language=lang,
            markdown=markdown.strip(),
            author=author,
            input_version=version,
        )
    )
    publish(
        db,
        business.id,
        "plan.section_saved",
        {"section": section_id, "language": lang, "author": author, "checked": result.checked},
    )
    db.commit()
    return result


def record_fact(
    db: Session,
    business: Business,
    *,
    label: str,
    value: float,
    unit: str | None,
    source_url: str,
    source_title: str = "",
    quote: str = "",
) -> Fact:
    """Remember a figure found in a source, so that text may quote it."""
    if not source_url.startswith(("https://", "http://")):
        raise ValueError("a fact needs a web address as its source")
    fact = Fact(
        business_id=business.id,
        label=label,
        value=value,
        unit=unit,
        source_url=source_url,
        source_title=source_title,
        quote=quote,
    )
    db.add(fact)
    db.flush()
    publish(
        db,
        business.id,
        "fact.recorded",
        {"id": fact.id, "label": label, "value": value, "unit": unit, "source_url": source_url},
    )
    db.commit()
    return fact
