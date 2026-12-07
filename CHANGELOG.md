# Changelog

## 0.3.0
- Added a SQLite persistence adapter using the Python standard library.
- Added persistent create/read/list/update operations and guarded lifecycle transitions.
- Added unique opportunity IDs and case-insensitive tender reference constraints.
- Added support for temporary shared in-memory SQLite databases.
- Added persistence tests and documented local storage and data-handling limitations.

## 0.2.0
- Added an in-memory tender register with duplicate checks and guarded lifecycle transitions.
- Added deadline filtering and pipeline summaries grouped by currency.
- Added editable qualification starter criteria and reusable score construction.
- Added JSON-compatible and Markdown bid decision reports.
- Expanded tests and documented the library limitations.

## 0.1.0
- Initial opportunity and bid qualification domain models.
