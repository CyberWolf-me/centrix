"""The mandate: what Centrix may do alone, what it asks about, what it may never do."""

import money_support as support
import pytest

from app.actions import registry
from app.mandate import service as mandate
from app.money.models import Mandate


@pytest.fixture
def w(monkeypatch, tmp_path):
    yield from support.world(monkeypatch, tmp_path)


def test_every_action_type_has_a_default():
    assert set(mandate.DEFAULTS) == set(registry.REGISTRY)


def test_the_defaults_are_written_on_first_read(w):
    assert w.db.query(Mandate).count() == 0
    rules = {r["action_type"]: (r["tier"], r["limit"]) for r in mandate.rules(w.db, w.business.id)}
    w.db.commit()
    assert rules["open_deposit"] == ("ask", 0)
    assert rules["transfer"] == ("ask", 0)
    assert rules["cancel_subscription"] == ("ask", 0)
    assert rules["set_sweep"] == ("ask", 0)
    assert rules["set_setaside"] == ("auto", 1_000_000)
    assert rules["loan_application"] == ("never", 0)
    assert rules["send_reminder"] == ("ask", 0)
    assert w.db.query(Mandate).count() == len(mandate.DEFAULTS)

    mandate.rules(w.db, w.business.id)  # a second read writes nothing more
    w.db.commit()
    assert w.db.query(Mandate).count() == len(mandate.DEFAULTS)


def test_auto_under_the_limit_ask_above_it_never_is_blocked(w):
    decide = mandate.decide
    assert decide(w.db, w.business.id, "set_setaside", 600_000) == "auto"
    assert decide(w.db, w.business.id, "set_setaside", 1_000_000) == "auto"
    assert decide(w.db, w.business.id, "set_setaside", 1_000_001) == "ask"
    assert decide(w.db, w.business.id, "open_deposit", 1) == "ask"
    assert decide(w.db, w.business.id, "loan_application", 0) == "blocked"
    assert decide(w.db, w.business.id, "launch_rocket", 0) == "blocked"
    assert mandate.tier(w.db, w.business.id, "loan_application", 5) == "never"
    assert mandate.tier(w.db, w.business.id, "set_setaside", 5) == "auto"


def test_changing_some_rules_leaves_the_others(w):
    out = mandate.set_rules(
        w.db,
        w.business.id,
        [
            {"action_type": "open_deposit", "tier": "auto", "limit": 5_000_000},
            {"action_type": "loan_application", "tier": "ask", "limit": 0},
        ],
    )
    w.db.commit()
    rules = {r["action_type"]: (r["tier"], r["limit"]) for r in out}
    assert rules["open_deposit"] == ("auto", 5_000_000)
    assert rules["loan_application"] == ("ask", 0)
    assert rules["set_setaside"] == ("auto", 1_000_000)
    assert mandate.decide(w.db, w.business.id, "open_deposit", 4_000_000) == "auto"
    assert mandate.decide(w.db, w.business.id, "open_deposit", 6_000_000) == "ask"
    assert mandate.decide(w.db, w.business.id, "loan_application", 1) == "ask"
    assert out == mandate.rules(w.db, w.business.id)


@pytest.mark.parametrize(
    "rule",
    [
        {"action_type": "launch_rocket", "tier": "ask", "limit": 0},
        {"action_type": "transfer", "tier": "always", "limit": 0},
        {"action_type": "transfer", "tier": "auto", "limit": -1},
        {"action_type": "transfer", "tier": "auto", "limit": 10.5},
    ],
)
def test_a_rule_that_makes_no_sense_is_refused_and_nothing_changes(w, rule):
    with pytest.raises(ValueError):
        mandate.set_rules(
            w.db, w.business.id, [{"action_type": "open_pot", "tier": "auto", "limit": 0}, rule]
        )
    w.db.rollback()
    assert mandate.decide(w.db, w.business.id, "open_pot", 0) == "ask"
