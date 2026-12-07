"""FastAPI application exposing the TenderFlow opportunity register."""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from tenderflow.models import Opportunity, OpportunityStage
from tenderflow.storage import SQLiteTenderStore


class OpportunityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    opportunity_id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=300)
    client: str = Field(min_length=1, max_length=200)
    reference: str = Field(min_length=1, max_length=150)
    scope_summary: str = Field(min_length=1, max_length=10_000)
    submission_deadline: date
    identified_on: date
    estimated_value: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="SAR", min_length=3, max_length=3)


class OpportunityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=300)
    client: str = Field(min_length=1, max_length=200)
    reference: str = Field(min_length=1, max_length=150)
    scope_summary: str = Field(min_length=1, max_length=10_000)
    submission_deadline: date
    identified_on: date
    estimated_value: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="SAR", min_length=3, max_length=3)


class StageTransition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: OpportunityStage


class OpportunityOutput(BaseModel):
    opportunity_id: str
    title: str
    client: str
    reference: str
    scope_summary: str
    submission_deadline: date
    identified_on: date
    stage: OpportunityStage
    estimated_value: Decimal | None
    currency: str


def _output(item: Opportunity) -> OpportunityOutput:
    return OpportunityOutput(
        opportunity_id=item.opportunity_id,
        title=item.title,
        client=item.client,
        reference=item.reference,
        scope_summary=item.scope_summary,
        submission_deadline=item.submission_deadline,
        identified_on=item.identified_on,
        stage=item.stage,
        estimated_value=item.estimated_value,
        currency=item.currency,
    )


def create_app(store: SQLiteTenderStore | None = None) -> FastAPI:
    """Create an API app; inject a store to isolate tests or embed the API."""
    database = os.getenv("TENDERFLOW_DATABASE", "tenderflow.db")
    repository = store or SQLiteTenderStore(Path(database))
    app = FastAPI(
        title="TenderFlow API",
        description=(
            "API for tender opportunity registration, lifecycle management, "
            "deadline monitoring and pipeline summaries."
        ),
        version="0.4.0",
    )
    app.state.tender_store = repository

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/opportunities",
        response_model=OpportunityOutput,
        status_code=status.HTTP_201_CREATED,
        tags=["opportunities"],
    )
    def create_opportunity(payload: OpportunityInput) -> OpportunityOutput:
        try:
            item = Opportunity(**payload.model_dump())
            repository.add(item)
            return _output(item)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            # SQLite uniqueness violations are surfaced as a conflict, not a server error.
            import sqlite3

            if isinstance(exc, sqlite3.IntegrityError):
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            raise

    @app.get(
        "/opportunities",
        response_model=list[OpportunityOutput],
        tags=["opportunities"],
    )
    def list_opportunities(
        stage: OpportunityStage | None = None,
        client: Annotated[str | None, Query(max_length=200)] = None,
    ) -> list[OpportunityOutput]:
        return [_output(item) for item in repository.list(stage=stage, client=client)]

    @app.get(
        "/opportunities/{opportunity_id}",
        response_model=OpportunityOutput,
        tags=["opportunities"],
    )
    def get_opportunity(opportunity_id: str) -> OpportunityOutput:
        try:
            return _output(repository.get(opportunity_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.put(
        "/opportunities/{opportunity_id}",
        response_model=OpportunityOutput,
        tags=["opportunities"],
    )
    def update_opportunity(
        opportunity_id: str, payload: OpportunityUpdate
    ) -> OpportunityOutput:
        try:
            current = repository.get(opportunity_id)
            updated = Opportunity(
                opportunity_id=current.opportunity_id,
                stage=current.stage,
                **payload.model_dump(),
            )
            repository.replace(updated)
            return _output(updated)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            import sqlite3

            if isinstance(exc, sqlite3.IntegrityError):
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            raise

    @app.post(
        "/opportunities/{opportunity_id}/transition",
        response_model=OpportunityOutput,
        tags=["opportunities"],
    )
    def transition_opportunity(
        opportunity_id: str, payload: StageTransition
    ) -> OpportunityOutput:
        try:
            return _output(repository.transition(opportunity_id, payload.stage))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/pipeline", tags=["reporting"])
    def pipeline_summary() -> dict[str, object]:
        items = repository.list()
        counts = {stage.value: 0 for stage in OpportunityStage}
        active = []
        for item in items:
            counts[item.stage.value] += 1
            if item.stage not in {
                OpportunityStage.WON,
                OpportunityStage.LOST,
                OpportunityStage.NO_BID,
            }:
                active.append(item)
        totals: dict[str, Decimal] = {}
        for item in active:
            if item.estimated_value is not None:
                totals[item.currency] = (
                    totals.get(item.currency, Decimal("0")) + item.estimated_value
                )
        return {
            "total_opportunities": len(items),
            "active_opportunities": len(active),
            "stage_counts": counts,
            "estimated_value_by_currency": {
                currency: str(value) for currency, value in sorted(totals.items())
            },
        }

    @app.get("/deadlines", response_model=list[OpportunityOutput], tags=["reporting"])
    def upcoming_deadlines(
        as_of: date = Query(default_factory=date.today),
        within_days: Annotated[int, Query(ge=0, le=365)] = 14,
    ) -> list[OpportunityOutput]:
        from datetime import timedelta

        end_date = as_of + timedelta(days=within_days)
        terminal = {
            OpportunityStage.WON,
            OpportunityStage.LOST,
            OpportunityStage.NO_BID,
        }
        due = [
            item
            for item in repository.list()
            if item.stage not in terminal
            and as_of <= item.submission_deadline <= end_date
        ]
        return [_output(item) for item in due]

    return app


app = create_app()
