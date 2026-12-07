# Changelog

## 0.4.0
- Added a FastAPI REST API for tender opportunity registration, retrieval, filtering, updating and lifecycle transitions.
- Added pipeline summary and upcoming-deadline endpoints.
- Added request validation and explicit HTTP responses for conflicts, invalid transitions and missing records.
- Added API integration tests and local server instructions.
- Documented security and deployment limitations.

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
