"""Tender opportunity and bid qualification domain models."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum


class OpportunityStage(StrEnum):
    IDENTIFIED = "identified"
    QUALIFYING = "qualifying"
    BID_APPROVED = "bid_approved"
    IN_PREPARATION = "in_preparation"
    SUBMITTED = "submitted"
    WON = "won"
    LOST = "lost"
    NO_BID = "no_bid"


TRANSITIONS = {
    OpportunityStage.IDENTIFIED: {OpportunityStage.QUALIFYING, OpportunityStage.NO_BID},
    OpportunityStage.QUALIFYING: {OpportunityStage.BID_APPROVED, OpportunityStage.NO_BID},
    OpportunityStage.BID_APPROVED: {OpportunityStage.IN_PREPARATION, OpportunityStage.NO_BID},
    OpportunityStage.IN_PREPARATION: {OpportunityStage.SUBMITTED, OpportunityStage.NO_BID},
    OpportunityStage.SUBMITTED: {OpportunityStage.WON, OpportunityStage.LOST},
    OpportunityStage.WON: set(),
    OpportunityStage.LOST: set(),
    OpportunityStage.NO_BID: set(),
}


@dataclass(frozen=True, slots=True)
class Opportunity:
    opportunity_id: str
    title: str
    client: str
    reference: str
    scope_summary: str
    submission_deadline: date
    identified_on: date
    stage: OpportunityStage = OpportunityStage.IDENTIFIED
    estimated_value: Decimal | None = None
    currency: str = "SAR"

    def __post_init__(self) -> None:
        for name in (
            "opportunity_id", "title", "client", "reference", "scope_summary", "currency"
        ):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} cannot be empty")
        if self.submission_deadline < self.identified_on:
            raise ValueError("submission_deadline cannot precede identified_on")
        if self.estimated_value is not None and self.estimated_value < 0:
            raise ValueError("estimated_value cannot be negative")

    def move_to(self, next_stage: OpportunityStage) -> "Opportunity":
        if next_stage not in TRANSITIONS[self.stage]:
            raise ValueError(f"Invalid transition: {self.stage} -> {next_stage}")
        return replace(self, stage=next_stage)


@dataclass(frozen=True, slots=True)
class CriterionScore:
    name: str
    weight: Decimal
    score: int
    rationale: str

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.rationale.strip():
            raise ValueError("criterion name and rationale are required")
        if self.weight <= 0:
            raise ValueError("weight must be greater than zero")
        if not 1 <= self.score <= 5:
            raise ValueError("score must be between 1 and 5")


@dataclass(frozen=True, slots=True)
class BidAssessment:
    opportunity_id: str
    criteria: tuple[CriterionScore, ...]
    threshold: Decimal

    def __post_init__(self) -> None:
        if not self.opportunity_id.strip():
            raise ValueError("opportunity_id cannot be empty")
        if not self.criteria:
            raise ValueError("at least one criterion is required")
        if not Decimal("0") <= self.threshold <= Decimal("100"):
            raise ValueError("threshold must be between 0 and 100")
        names = [item.name.casefold() for item in self.criteria]
        if len(names) != len(set(names)):
            raise ValueError("criterion names must be unique")

    @property
    def weighted_score(self) -> Decimal:
        return calculate_weighted_score(self.criteria)

    @property
    def recommendation(self) -> str:
        return "go" if self.weighted_score >= self.threshold else "no_go"


def calculate_weighted_score(criteria: Iterable[CriterionScore]) -> Decimal:
    items = tuple(criteria)
    if not items:
        raise ValueError("at least one criterion is required")
    total_weight = sum((item.weight for item in items), Decimal("0"))
    weighted_points = sum(
        (item.weight * Decimal(item.score) for item in items), Decimal("0")
    )
    return (weighted_points / (total_weight * Decimal("5"))) * Decimal("100")
