"""SQLite persistence adapter with append-only opportunity audit events."""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from tenderflow.models import Opportunity, OpportunityStage


class SQLiteTenderStore:
    """Persist opportunities and their change history in SQLite."""

    def __init__(self, database: str | Path) -> None:
        self.database = str(database)
        self._uri = self.database.startswith("file:")
        self._keeper: sqlite3.Connection | None = None
        if self.database == ":memory:":
            self.database = f"file:tenderflow_{id(self)}?mode=memory&cache=shared"
            self._uri = True
            self._keeper = sqlite3.connect(self.database, uri=True)
        elif not self._uri:
            Path(self.database).expanduser().resolve().parent.mkdir(
                parents=True, exist_ok=True
            )
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database, timeout=10, uri=self._uri)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def close(self) -> None:
        """Release the shared in-memory database keeper, if present."""
        if self._keeper is not None:
            self._keeper.close()
            self._keeper = None

    def __enter__(self) -> SQLiteTenderStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS opportunities (
                    opportunity_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    client TEXT NOT NULL,
                    reference TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    scope_summary TEXT NOT NULL,
                    submission_deadline TEXT NOT NULL,
                    identified_on TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    estimated_value TEXT,
                    currency TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    opportunity_id TEXT NOT NULL,
                    before_stage TEXT,
                    after_stage TEXT,
                    details TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_opportunity "
                "ON audit_events(opportunity_id, event_id DESC)"
            )

    @staticmethod
    def _audit(
        connection: sqlite3.Connection,
        *,
        actor: str,
        action: str,
        opportunity_id: str,
        before_stage: str | None,
        after_stage: str | None,
        details: dict[str, object],
    ) -> None:
        connection.execute(
            """
            INSERT INTO audit_events (
                occurred_at, actor, action, opportunity_id,
                before_stage, after_stage, details
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now(timezone.utc).isoformat(),
                actor,
                action,
                opportunity_id,
                before_stage,
                after_stage,
                json.dumps(details, sort_keys=True, default=str),
            ),
        )

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Opportunity:
        return Opportunity(
            opportunity_id=row["opportunity_id"],
            title=row["title"],
            client=row["client"],
            reference=row["reference"],
            scope_summary=row["scope_summary"],
            submission_deadline=date.fromisoformat(row["submission_deadline"]),
            identified_on=date.fromisoformat(row["identified_on"]),
            stage=OpportunityStage(row["stage"]),
            estimated_value=(
                Decimal(row["estimated_value"])
                if row["estimated_value"] is not None
                else None
            ),
            currency=row["currency"],
        )

    @staticmethod
    def _values(item: Opportunity) -> tuple[object, ...]:
        return (
            item.opportunity_id,
            item.title,
            item.client,
            item.reference,
            item.scope_summary,
            item.submission_deadline.isoformat(),
            item.identified_on.isoformat(),
            item.stage.value,
            str(item.estimated_value) if item.estimated_value is not None else None,
            item.currency,
        )

    def add(self, opportunity: Opportunity, *, actor: str = "system") -> None:
        """Insert an opportunity and its creation event atomically."""
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO opportunities (
                    opportunity_id, title, client, reference, scope_summary,
                    submission_deadline, identified_on, stage, estimated_value, currency
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._values(opportunity),
            )
            self._audit(
                connection,
                actor=actor,
                action="created",
                opportunity_id=opportunity.opportunity_id,
                before_stage=None,
                after_stage=opportunity.stage.value,
                details={"reference": opportunity.reference, "title": opportunity.title},
            )

    def get(self, opportunity_id: str) -> Opportunity:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM opportunities WHERE opportunity_id = ?",
                (opportunity_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Unknown opportunity_id: {opportunity_id}")
        return self._from_row(row)

    def list(
        self,
        *,
        stage: OpportunityStage | None = None,
        client: str | None = None,
    ) -> tuple[Opportunity, ...]:
        clauses: list[str] = []
        parameters: list[str] = []
        if stage is not None:
            clauses.append("stage = ?")
            parameters.append(stage.value)
        if client is not None:
            clauses.append("client = ? COLLATE NOCASE")
            parameters.append(client)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM opportunities"
                + where
                + " ORDER BY submission_deadline, title COLLATE NOCASE",
                parameters,
            ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def replace(self, opportunity: Opportunity, *, actor: str = "system") -> None:
        """Update non-stage fields and record the change in the same transaction."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM opportunities WHERE opportunity_id = ?",
                (opportunity.opportunity_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Unknown opportunity_id: {opportunity.opportunity_id}")
            current = self._from_row(row)
            if current.stage != opportunity.stage:
                raise ValueError("Use transition() to change an opportunity stage")
            connection.execute(
                """
                UPDATE opportunities SET
                    title = ?, client = ?, reference = ?, scope_summary = ?,
                    submission_deadline = ?, identified_on = ?, estimated_value = ?,
                    currency = ?
                WHERE opportunity_id = ?
                """,
                (
                    opportunity.title,
                    opportunity.client,
                    opportunity.reference,
                    opportunity.scope_summary,
                    opportunity.submission_deadline.isoformat(),
                    opportunity.identified_on.isoformat(),
                    str(opportunity.estimated_value)
                    if opportunity.estimated_value is not None
                    else None,
                    opportunity.currency,
                    opportunity.opportunity_id,
                ),
            )
            self._audit(
                connection,
                actor=actor,
                action="updated",
                opportunity_id=opportunity.opportunity_id,
                before_stage=current.stage.value,
                after_stage=opportunity.stage.value,
                details={
                    "changed_fields": [
                        name
                        for name in (
                            "title", "client", "reference", "scope_summary",
                            "submission_deadline", "identified_on",
                            "estimated_value", "currency",
                        )
                        if getattr(current, name) != getattr(opportunity, name)
                    ]
                },
            )

    def transition(
        self,
        opportunity_id: str,
        next_stage: OpportunityStage,
        *,
        actor: str = "system",
    ) -> Opportunity:
        """Apply a lifecycle transition and audit event atomically."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM opportunities WHERE opportunity_id = ?",
                (opportunity_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Unknown opportunity_id: {opportunity_id}")
            current = self._from_row(row)
            updated = current.move_to(next_stage)
            connection.execute(
                "UPDATE opportunities SET stage = ? WHERE opportunity_id = ?",
                (updated.stage.value, opportunity_id),
            )
            self._audit(
                connection,
                actor=actor,
                action="stage_transition",
                opportunity_id=opportunity_id,
                before_stage=current.stage.value,
                after_stage=updated.stage.value,
                details={},
            )
        return updated

    def list_audit_events(
        self, *, opportunity_id: str | None = None, limit: int = 100
    ) -> tuple[dict[str, object], ...]:
        """Return newest audit events first, optionally scoped to one opportunity."""
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        query = "SELECT * FROM audit_events"
        parameters: list[object] = []
        if opportunity_id is not None:
            query += " WHERE opportunity_id = ?"
            parameters.append(opportunity_id)
        query += " ORDER BY event_id DESC LIMIT ?"
        parameters.append(limit)
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return tuple(
            {
                "event_id": row["event_id"],
                "occurred_at": row["occurred_at"],
                "actor": row["actor"],
                "action": row["action"],
                "opportunity_id": row["opportunity_id"],
                "before_stage": row["before_stage"],
                "after_stage": row["after_stage"],
                "details": json.loads(row["details"]),
            }
            for row in rows
        )

    def count(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM opportunities"
            ).fetchone()
        return int(row["total"])
