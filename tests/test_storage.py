import sqlite3
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from tenderflow.models import Opportunity, OpportunityStage
from tenderflow.storage import SQLiteTenderStore


def make_opportunity(opportunity_id: str = "T-001") -> Opportunity:
    return Opportunity(
        opportunity_id=opportunity_id,
        title="Inspection services",
        client="Example Client",
        reference=f"RFQ-{opportunity_id}",
        scope_summary="Inspection and reporting",
        submission_deadline=date(2027, 2, 15),
        identified_on=date(2026, 12, 1),
        estimated_value=Decimal("125000.50"),
        currency="SAR",
    )


def test_persists_opportunity_across_store_instances(tmp_path) -> None:
    database = tmp_path / "tenders.sqlite3"
    with SQLiteTenderStore(database) as first:
        first.add(make_opportunity())

    with SQLiteTenderStore(database) as second:
        saved = second.get("T-001")
        assert saved == make_opportunity()
        assert saved.estimated_value == Decimal("125000.50")


def test_rejects_duplicate_ids_and_case_insensitive_references(tmp_path) -> None:
    store = SQLiteTenderStore(tmp_path / "tenders.db")
    item = make_opportunity()
    store.add(item)

    with pytest.raises(sqlite3.IntegrityError):
        store.add(item)
    duplicate_reference = replace(
        make_opportunity("T-002"), reference=item.reference.lower()
    )
    with pytest.raises(sqlite3.IntegrityError):
        store.add(duplicate_reference)


def test_filters_and_orders_opportunities(tmp_path) -> None:
    store = SQLiteTenderStore(tmp_path / "tenders.db")
    store.add(make_opportunity("T-002"))
    earlier = replace(
        make_opportunity("T-001"),
        submission_deadline=date(2027, 1, 10),
        client="Another Client",
    )
    store.add(earlier)

    assert [item.opportunity_id for item in store.list()] == ["T-001", "T-002"]
    assert [item.opportunity_id for item in store.list(client="another client")] == [
        "T-001"
    ]


def test_transition_is_validated_and_persisted(tmp_path) -> None:
    store = SQLiteTenderStore(tmp_path / "tenders.db")
    store.add(make_opportunity())

    updated = store.transition("T-001", OpportunityStage.QUALIFYING)
    assert updated.stage == OpportunityStage.QUALIFYING
    assert store.get("T-001").stage == OpportunityStage.QUALIFYING
    with pytest.raises(ValueError, match="Invalid transition"):
        store.transition("T-001", OpportunityStage.WON)


def test_replace_cannot_bypass_lifecycle(tmp_path) -> None:
    store = SQLiteTenderStore(tmp_path / "tenders.db")
    item = make_opportunity()
    store.add(item)

    with pytest.raises(ValueError, match="Use transition"):
        store.replace(replace(item, stage=OpportunityStage.WON))
    updated = replace(item, title="Updated scope title")
    store.replace(updated)
    assert store.get("T-001").title == "Updated scope title"


def test_count_and_unknown_id(tmp_path) -> None:
    store = SQLiteTenderStore(tmp_path / "tenders.db")
    assert store.count() == 0
    with pytest.raises(KeyError, match="Unknown"):
        store.get("missing")
    store.add(make_opportunity())
    assert store.count() == 1


def test_shared_in_memory_database(tmp_path) -> None:
    del tmp_path
    store = SQLiteTenderStore(":memory:")
    store.add(make_opportunity())
    assert store.get("T-001") == make_opportunity()
    store.close()
