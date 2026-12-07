# TenderFlow

A lightweight tender qualification and bid/no-bid toolkit with persistent storage and a REST API for opportunity management.

## Features

- Opportunity records, lifecycle controls and weighted bid qualification
- SQLite persistence using the Python standard library
- FastAPI endpoints for creating, listing, retrieving, updating and transitioning opportunities
- Pipeline summary and upcoming-deadline endpoints
- Duplicate ID/reference protection and structured decision reports

## Installation and tests

```bash
python -m pip install -e ".[server,dev]"
pytest
ruff check .
```

## Run locally

```bash
uvicorn tenderflow.api:app --reload
```

By default, the API stores data in `tenderflow.db`. Set `TENDERFLOW_DATABASE` to use another SQLite file.

Open http://127.0.0.1:8000/docs for interactive API documentation.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Service health |
| POST | /opportunities | Register a tender |
| GET | /opportunities | List and filter tenders |
| GET | /opportunities/{opportunity_id} | Retrieve a tender |
| PUT | /opportunities/{opportunity_id} | Update details without changing stage |
| POST | /opportunities/{opportunity_id}/transition | Apply a valid lifecycle transition |
| GET | /pipeline | Stage counts and active estimated value by currency |
| GET | /deadlines | Find active opportunities due in a date window |

Example create request:

```json
{
  "opportunity_id": "OPP-001",
  "title": "Industrial inspection services",
  "client": "Example Client",
  "reference": "RFQ-001",
  "scope_summary": "Inspection and reporting services",
  "submission_deadline": "2027-03-30",
  "identified_on": "2026-12-01",
  "estimated_value": "250000.00",
  "currency": "SAR"
}
```

The API returns HTTP 409 for duplicate references and invalid lifecycle transitions, HTTP 404 for unknown records, and HTTP 422 for invalid input.

## Security and deployment limitations

This release is an API foundation, not a production-ready multi-user service. Authentication, role-based access control, audit logging, rate limiting, attachment storage and encrypted database files are not yet implemented. Do not expose it directly to the public internet or store confidential tender documents until those controls are implemented and reviewed. SQLite is intended for local/single-application use.

TenderFlow does not integrate with Etimad or private procurement portals. Users remain responsible for verifying tender requirements, eligibility, deadlines, contractual terms and commercial assumptions.

MIT licensed.
