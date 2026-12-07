# Changelog

## 0.5.0
- Added bearer-token authentication for all tender, reporting and audit API routes.
- Protected routes fail closed with HTTP 503 when no API token is configured.
- Added constant-time bearer token comparison.
- Added transactional SQLite audit events for opportunity creation, edits and lifecycle transitions.
- Added read-only audit history API with opportunity filtering and bounded result limits.
- Added a responsive browser dashboard for pipeline KPIs, stage distribution, opportunity registration and lifecycle actions.
- Dashboard keeps the bearer token in page memory only.
- Added security boundary and deployment documentation.

## 0.4.0
- Added a FastAPI REST API for tender opportunity registration, retrieval, filtering, updating and lifecycle transitions.
- Added pipeline summary and upcoming-deadline endpoints.
- Added request validation and HTTP responses for conflicts, invalid transitions and missing records.
- Added API integration tests and local server instructions.

## 0.3.0
- Added SQLite persistence using the Python standard library.
- Added persistent create/read/list/update operations and guarded lifecycle transitions.
- Added unique opportunity IDs and case-insensitive tender reference constraints.
- Added shared in-memory SQLite support and persistence tests.

## 0.2.0
- Added in-memory tender register, deadline filtering and pipeline summaries.
- Added editable qualification criteria and bid decision reports.

## 0.1.0
- Initial opportunity and bid qualification domain models.
