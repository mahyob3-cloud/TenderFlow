"""Authenticated FastAPI application for TenderFlow."""

from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from tenderflow.models import Opportunity, OpportunityStage
from tenderflow.storage import SQLiteTenderStore

BEARER = HTTPBearer(auto_error=False)
BEARER_DEPENDENCY = Depends(BEARER)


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


def create_app(
    store: SQLiteTenderStore | None = None, *, api_token: str | None = None
) -> FastAPI:
    """Create the API; protected routes require a configured bearer token."""
    database = os.getenv("TENDERFLOW_DATABASE", "tenderflow.db")
    repository = store or SQLiteTenderStore(Path(database))
    configured_token = api_token if api_token is not None else os.getenv("TENDERFLOW_API_TOKEN")
    app = FastAPI(
        title="TenderFlow API",
        description="Authenticated tender management, reporting and audit API.",
        version="0.5.0",
    )
    app.state.tender_store = repository

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    def require_api_token(
        credentials: HTTPAuthorizationCredentials | None = BEARER_DEPENDENCY,
    ) -> str:
        if not configured_token or len(configured_token) < 32:
            raise HTTPException(
                status_code=503,
                detail="Set TENDERFLOW_API_TOKEN to a random value of at least 32 characters.",
            )
        if credentials is None or not secrets.compare_digest(
            credentials.credentials, configured_token
        ):
            raise HTTPException(
                status_code=401,
                detail="A valid bearer token is required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return "authenticated-api-client"

    protected = [Depends(require_api_token)]

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/dashboard", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(Path(__file__).parent / "static" / "dashboard.html")

    @app.post(
        "/opportunities",
        response_model=OpportunityOutput,
        status_code=status.HTTP_201_CREATED,
        tags=["opportunities"],
        dependencies=protected,
    )
    def create_opportunity(payload: OpportunityInput) -> OpportunityOutput:
        try:
            item = Opportunity(**payload.model_dump())
            repository.add(item, actor="authenticated-api-client")
            return _output(item)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get(
        "/opportunities",
        response_model=list[OpportunityOutput],
        tags=["opportunities"],
        dependencies=protected,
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
        dependencies=protected,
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
        dependencies=protected,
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
            repository.replace(updated, actor="authenticated-api-client")
            return _output(updated)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post(
        "/opportunities/{opportunity_id}/transition",
        response_model=OpportunityOutput,
        tags=["opportunities"],
        dependencies=protected,
    )
    def transition_opportunity(
        opportunity_id: str, payload: StageTransition
    ) -> OpportunityOutput:
        try:
            return _output(
                repository.transition(
                    opportunity_id, payload.stage, actor="authenticated-api-client"
                )
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/pipeline", tags=["reporting"], dependencies=protected)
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

    @app.get(
        "/deadlines",
        response_model=list[OpportunityOutput],
        tags=["reporting"],
        dependencies=protected,
    )
    def upcoming_deadlines(
        as_of: date | None = None,
        within_days: Annotated[int, Query(ge=0, le=365)] = 14,
    ) -> list[OpportunityOutput]:
        reference_date = as_of or date.today()
        end_date = reference_date + timedelta(days=within_days)
        terminal = {
            OpportunityStage.WON,
            OpportunityStage.LOST,
            OpportunityStage.NO_BID,
        }
        due = [
            item
            for item in repository.list()
            if item.stage not in terminal
            and reference_date <= item.submission_deadline <= end_date
        ]
        return [_output(item) for item in due]

    @app.get("/audit-log", tags=["audit"], dependencies=protected)
    def audit_log(
        opportunity_id: str | None = None,
        limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    ) -> list[dict[str, object]]:
        return list(
            repository.list_audit_events(opportunity_id=opportunity_id, limit=limit)
        )

    return app


app = create_app()
