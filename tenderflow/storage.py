"""SQLite persistence adapter for TenderFlow opportunities.

The adapter uses only the Python standard library. It is intended for local,
single-application use; production multi-user deployments should add an
application service layer and evaluate a server database.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

from tenderflow.models import Opportunity, OpportunityStage


class SQLiteTenderStore:
    """Persist opportunities in a local SQLite database."""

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
        """Release the shared in-memory database keeper, if one is in use."""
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

    def add(self, opportunity: Opportunity) -> None:
        """Insert an opportunity; IDs and tender references must be unique."""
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

    def replace(self, opportunity: Opportunity) -> None:
        """Update non-stage fields; lifecycle changes must use transition()."""
        current = self.get(opportunity.opportunity_id)
        if current.stage != opportunity.stage:
            raise ValueError("Use transition() to change an opportunity stage")
        with self._connect() as connection:
            cursor = connection.execute(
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
            if cursor.rowcount != 1:
                raise KeyError(f"Unknown opportunity_id: {opportunity.opportunity_id}")

    def transition(
        self, opportunity_id: str, next_stage: OpportunityStage
    ) -> Opportunity:
        """Apply a validated lifecycle transition atomically."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM opportunities WHERE opportunity_id = ?",
                (opportunity_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Unknown opportunity_id: {opportunity_id}")
            updated = self._from_row(row).move_to(next_stage)
            connection.execute(
                "UPDATE opportunities SET stage = ? WHERE opportunity_id = ?",
                (updated.stage.value, opportunity_id),
            )
        return updated

    def count(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM opportunities"
            ).fetchone()
        return int(row["total"])
