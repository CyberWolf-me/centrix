"""The user's answer about a row reaches the ledger and the proposals."""

import pytest
from sqlalchemy import select

from app import db as database
from app.api import money as api
from app.config import get_settings
from app.db import Business
from app.money import personas, view
from app.money.models import Proposal, Txn


@pytest.fixture
def sardor():
    get_settings.cache_clear()
    database.init_engine("sqlite://")
    with database.session() as db:
        business = Business(kind="personal", business_type="personal", language="en")
        db.add(business)
        db.flush()
        personas.seed(db, business, "sardor")
        db.commit()
        yield db, business


def _rent(db, business):
    return db.scalars(
        select(Txn).where(Txn.business_id == business.id, Txn.category == "rent_income")
    ).all()


def test_not_rent_is_written_for_every_payment_and_withdraws_the_proposal(sardor):
    db, business = sardor
    rent = _rent(db, business)
    assert len(rent) >= 2
    proposal = Proposal(
        business_id=business.id,
        kind="rent_declaration",
        status="proposed",
        title="Declare rent",
        steps={},
        action={"type": "prepare_declaration"},
    )
    db.add(proposal)
    db.commit()

    out = api.patch_transaction(
        business.id, rent[0].id, api.TxnPatch(category="family", same_payer=True), db
    )

    assert out["changed"] == len(rent)
    assert _rent(db, business) == []
    assert all(row.tax_class != "rent" and not row.needs_review for row in rent)
    assert proposal.status == "declined"
    findings = view.overview(db, business, "en")["tax"]["findings"]
    assert "rent_undeclared" not in [item["kind"] for item in findings]


def test_yes_rent_keeps_the_proposal(sardor):
    db, business = sardor
    rent = _rent(db, business)
    proposal = Proposal(
        business_id=business.id,
        kind="rent_declaration",
        status="proposed",
        title="Declare rent",
        steps={},
        action={"type": "prepare_declaration"},
    )
    db.add(proposal)
    db.commit()

    api.patch_transaction(
        business.id, rent[0].id, api.TxnPatch(category="rent_income", same_payer=True), db
    )

    assert len(_rent(db, business)) == len(rent)
    assert proposal.status == "proposed"
