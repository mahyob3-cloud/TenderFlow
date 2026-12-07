# TenderFlow

A lightweight tender qualification and bid/no-bid toolkit with SQLite persistence, an authenticated REST API, an append-only change history and a browser dashboard.

TenderFlow works with user-entered tender data. It does not scrape portals, store procurement-portal credentials or replace commercial judgment.

## Features

- Tender opportunity register with guarded bid lifecycle transitions
- Weighted 1–5 qualification scoring and organization-defined thresholds
- SQLite persistence using the Python standard library
- Bearer-token protection for all opportunity, reporting and audit API routes
- Constant-time token comparison and fail-closed behavior when no token is configured
- Transactional audit events for opportunity creation, edits and stage changes
- Audit filtering by opportunity and bounded event limits
- Browser dashboard for pipeline KPIs, stage distribution, tender filtering, creation and stage progression
- Deadline monitoring and estimated value summaries by currency
- JSON-compatible and Markdown bid decision reports

## Installation

```bash
python -m pip install -e ".[server,dev]"
pytest
ruff check .
```

## Configure and run

Set a cryptographically random API token of at least 32 characters before starting the service. The application refuses access to protected routes if the token is missing or too short. It also returns basic anti-framing, MIME-sniffing and referrer security headers.

Linux/macOS:

```bash
export TENDERFLOW_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export TENDERFLOW_DATABASE="./data/tenderflow.sqlite3"
uvicorn tenderflow.api:app --host 127.0.0.1 --port 8000
```

PowerShell:

```powershell
$env:TENDERFLOW_API_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:TENDERFLOW_DATABASE = ".\data\tenderflow.sqlite3"
uvicorn tenderflow.api:app --host 127.0.0.1 --port 8000
```

Open the dashboard at http://127.0.0.1:8000/dashboard and enter the API token. The token is held in page memory only and is not written to local storage. Interactive API documentation is at http://127.0.0.1:8000/docs.

Use HTTPS and a production ASGI deployment behind a trusted reverse proxy before allowing remote access. Do not commit API tokens or database files.

## API endpoints

| Method | Endpoint | Purpose | Access |
|---|---|---|---|
| GET | /health | Service health | Public |
| GET | /dashboard | Browser dashboard | Page public; data protected |
| POST | /opportunities | Register a tender | Bearer token |
| GET | /opportunities | List and filter tenders | Bearer token |
| GET | /opportunities/{opportunity_id} | Retrieve a tender | Bearer token |
| PUT | /opportunities/{opportunity_id} | Update details without changing stage | Bearer token |
| POST | /opportunities/{opportunity_id}/transition | Apply a valid lifecycle transition | Bearer token |
| GET | /pipeline | Stage counts and active estimated value by currency | Bearer token |
| GET | /deadlines | Find active opportunities due in a date window | Bearer token |
| GET | /audit-log | Read newest audit events; optional opportunity_id and limit | Bearer token |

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

Send the header `Authorization: Bearer <token>` with protected API requests. Duplicate tender references return HTTP 409; invalid lifecycle transitions return HTTP 409; unknown records return HTTP 404; invalid input returns HTTP 422. A missing server token causes protected endpoints to return HTTP 503 rather than operating without authentication.

## Audit history

Creation, detail updates and lifecycle transitions write audit events in the same SQLite transaction as the business change. Events include UTC timestamp, actor label, action, opportunity ID, before/after stage and limited change metadata. The API exposes read-only event retrieval.

The current actor label is a shared service identity (`authenticated-api-client`), not an individual user identity. The event table has no application update/delete endpoint, but this is not a cryptographically tamper-evident log. Restrict database file access and back it up securely.

## Security boundaries

This release adds a shared bearer-token gate, not individual accounts or role-based access control. It does not yet include token rotation/revocation, multi-user identity, rate limiting, CSRF protections for cookie sessions, encrypted database files, attachment storage or a tamper-evident audit ledger. The dashboard holds the token in memory, but anyone with the token can perform the API actions available to that service identity.

SQLite is intended for local or single-application use. Do not expose this early-stage application directly to the public internet or use it as the system of record for confidential or regulated tenders without a security review and the missing controls.

TenderFlow does not integrate with Etimad or private procurement portals. Users remain responsible for verifying tender requirements, eligibility, deadlines, contractual terms and commercial assumptions.

MIT licensed.
