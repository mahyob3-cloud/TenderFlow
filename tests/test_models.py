from datetime import date
from decimal import Decimal

import pytest

from tenderflow.models import (
    BidAssessment,
    CriterionScore,
    Opportunity,
    OpportunityStage,
)


def opportunity() -> Opportunity:
    return Opportunity(
        opportunity_id="OPP-001",
        title="Industrial inspection services",
        client="Example Client",
        reference="RFQ-001",
        scope_summary="Inspection and reporting services",
        submission_deadline=date(2026, 3, 1),
        identified_on=date(2026, 1, 1),
    )


def test_opportunity_lifecycle() -> None:
    item = opportunity()
    item = item.move_to(OpportunityStage.QUALIFYING)
    item = item.move_to(OpportunityStage.BID_APPROVED)
    item = item.move_to(OpportunityStage.IN_PREPARATION)
    item = item.move_to(OpportunityStage.SUBMITTED)
    assert item.stage == OpportunityStage.SUBMITTED
    with pytest.raises(ValueError, match="Invalid transition"):
        item.move_to(OpportunityStage.NO_BID)


def test_weighted_score_and_recommendation() -> None:
    assessment = BidAssessment(
        opportunity_id="OPP-001",
        criteria=(
            CriterionScore("Technical fit", Decimal("2"), 5, "Strong service match"),
            CriterionScore("Capacity", Decimal("1"), 3, "Capacity available"),
        ),
        threshold=Decimal("70"),
    )
    assert assessment.weighted_score == Decimal("86.66666666666666666666666667")
    assert assessment.recommendation == "go"


def test_invalid_scores_are_rejected() -> None:
    with pytest.raises(ValueError, match="between 1 and 5"):
        CriterionScore("Capacity", Decimal("1"), 6, "Out of range")


def test_duplicate_criteria_are_rejected() -> None:
    criterion = CriterionScore("Price", Decimal("1"), 4, "Competitive")
    with pytest.raises(ValueError, match="unique"):
        BidAssessment(
            opportunity_id="OPP-001",
            criteria=(criterion, criterion),
            threshold=Decimal("60"),
        )


def test_deadline_must_not_precede_identification() -> None:
    with pytest.raises(ValueError, match="cannot precede"):
        Opportunity(
            opportunity_id="OPP-2",
            title="Late",
            client="Client",
            reference="R-2",
            scope_summary="Scope",
            submission_deadline=date(2025, 12, 1),
            identified_on=date(2026, 1, 1),
        )
