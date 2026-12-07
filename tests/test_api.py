from datetime import date

from fastapi.testclient import TestClient

from tenderflow.api import create_app
from tenderflow.storage import SQLiteTenderStore


def client(tmp_path) -> TestClient:
    return TestClient(create_app(SQLiteTenderStore(tmp_path / "api.sqlite3")))


def payload(opportunity_id: str = "API-001") -> dict[str, object]:
    return {
        "opportunity_id": opportunity_id,
        "title": "Industrial inspection",
        "client": "Example Client",
        "reference": f"RFQ-{opportunity_id}",
        "scope_summary": "Inspection and reporting",
        "submission_deadline": "2027-02-15",
        "identified_on": "2026-12-01",
        "estimated_value": "125000.50",
        "currency": "SAR",
    }


def test_create_get_and_list_opportunities(tmp_path) -> None:
    api = client(tmp_path)
    created = api.post("/opportunities", json=payload())
    assert created.status_code == 201
    assert created.json()["stage"] == "identified"
    assert api.get("/opportunities/API-001").status_code == 200
    assert len(api.get("/opportunities").json()) == 1


def test_duplicate_reference_returns_conflict(tmp_path) -> None:
    api = client(tmp_path)
    assert api.post("/opportunities", json=payload()).status_code == 201
    duplicate = payload("API-002")
    duplicate["reference"] = "rfq-api-001"
    assert api.post("/opportunities", json=duplicate).status_code == 409


def test_transition_and_invalid_transition(tmp_path) -> None:
    api = client(tmp_path)
    api.post("/opportunities", json=payload())
    moved = api.post(
        "/opportunities/API-001/transition", json={"stage": "qualifying"}
    )
    assert moved.status_code == 200
    assert moved.json()["stage"] == "qualifying"
    invalid = api.post(
        "/opportunities/API-001/transition", json={"stage": "won"}
    )
    assert invalid.status_code == 409


def test_update_does_not_change_lifecycle(tmp_path) -> None:
    api = client(tmp_path)
    api.post("/opportunities", json=payload())
    updated = payload()
    updated.pop("opportunity_id")
    updated["reference"] = "RFQ-UPDATED"
    updated["title"] = "Revised inspection scope"
    response = api.put("/opportunities/API-001", json=updated)
    assert response.status_code == 200
    assert response.json()["title"] == "Revised inspection scope"
    assert response.json()["stage"] == "identified"


def test_pipeline_and_deadline_endpoints(tmp_path) -> None:
    api = client(tmp_path)
    api.post("/opportunities", json=payload())
    summary = api.get("/pipeline").json()
    assert summary["total_opportunities"] == 1
    assert summary["estimated_value_by_currency"] == {"SAR": "125000.50"}
    due = api.get(
        "/deadlines",
        params={"as_of": date(2027, 2, 1).isoformat(), "within_days": 30},
    )
    assert len(due.json()) == 1


def test_not_found_and_health(tmp_path) -> None:
    api = client(tmp_path)
    assert api.get("/health").json() == {"status": "ok"}
    assert api.get("/opportunities/missing").status_code == 404
