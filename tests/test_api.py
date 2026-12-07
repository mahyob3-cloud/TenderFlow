from datetime import date

from fastapi.testclient import TestClient

from tenderflow.api import create_app
from tenderflow.storage import SQLiteTenderStore


def client(tmp_path) -> TestClient:
    return TestClient(
        create_app(SQLiteTenderStore(tmp_path / "api.sqlite3"), api_token="test-secret-token-with-at-least-32-characters"),
        headers={"Authorization": "Bearer test-secret-token-with-at-least-32-characters"},
    )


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


def test_api_requires_bearer_token(tmp_path) -> None:
    api = TestClient(create_app(SQLiteTenderStore(tmp_path / "locked.sqlite3"), api_token="a-secret-token-with-at-least-thirty-two-characters"))
    assert api.get("/health").status_code == 200
    assert api.get("/health").headers["x-frame-options"] == "DENY"
    assert api.get("/opportunities").status_code == 401
    assert api.get(
        "/opportunities", headers={"Authorization": "Bearer wrong"}
    ).status_code == 401
    assert api.get(
        "/opportunities", headers={"Authorization": "Bearer a-secret-token-with-at-least-thirty-two-characters"}
    ).status_code == 200


def test_api_refuses_data_access_without_configured_secret(tmp_path) -> None:
    api = TestClient(create_app(SQLiteTenderStore(tmp_path / "unconfigured.sqlite3")))
    assert api.get("/opportunities").status_code == 503


def test_audit_log_records_create_update_and_transition(tmp_path) -> None:
    api = client(tmp_path)
    api.post("/opportunities", json=payload())
    update = payload()
    update.pop("opportunity_id")
    update["reference"] = "RFQ-CHANGED"
    update["title"] = "Updated title"
    api.put("/opportunities/API-001", json=update)
    api.post("/opportunities/API-001/transition", json={"stage": "qualifying"})
    events = api.get("/audit-log?opportunity_id=API-001").json()
    assert [event["action"] for event in events] == [
        "stage_transition", "updated", "created"
    ]
    assert events[0]["before_stage"] == "identified"
    assert events[0]["after_stage"] == "qualifying"


def test_dashboard_is_served(tmp_path) -> None:
    api = client(tmp_path)
    response = api.get("/dashboard")
    assert response.status_code == 200
    assert "Tender operations workspace" in response.text
