"""The model's own words reach the research screen only in the run's language, and a run the
server left unfinished when it restarted is closed instead of "thinking" forever."""

from sqlalchemy import select

from app import db as database
from app.agent import narrate, runs
from app.db import AgentRun, Business, Event


def test_a_sentence_in_the_runs_alphabet_passes_with_names_from_the_other():
    assert narrate.in_language("Endi Chilonzorda ijara narxlarini qidiraman (olx.uz).", "uz")
    assert narrate.in_language("Читаю объявления на OLX и вакансии на hh.uz.", "ru")
    assert narrate.in_language("I'll read the listing «Аренда кафе» on realting.uz next.", "en")
    assert narrate.in_language("OK", "ru")


def test_a_sentence_that_drifted_into_another_language_does_not():
    russian = "Теперь исследую рынок: аренда, зарплаты, конкуренты и налоги."
    assert not narrate.in_language(russian, "uz")
    assert not narrate.in_language(russian, "en")
    assert not narrate.in_language("I'll now look at the official district statistics.", "ru")


def test_a_run_left_running_by_a_restart_is_closed_and_its_screen_is_told():
    database.init_engine("sqlite://")
    with database.session() as db:
        business = Business(id="b1", kind="startup", business_type="cafe", stage="idea")
        db.add(business)
        db.flush()
        left = AgentRun(business_id="b1", kind="plan", mode="ai", status="running", language="uz")
        done = AgentRun(business_id="b1", kind="plan", mode="ai", status="done", language="uz")
        db.add_all([left, done])
        db.commit()

        assert runs.close_interrupted(db) == 1
        assert (left.status, left.detail) == ("stopped", runs.INTERRUPTED)
        assert done.status == "done"
        finished = db.scalars(select(Event).where(Event.type == "run.finished")).one().payload
        assert (finished["run_id"], finished["status"]) == (left.id, "stopped")
        assert runs.close_interrupted(db) == 0
