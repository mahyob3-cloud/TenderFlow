from datetime import date
from decimal import Decimal

import pytest

from tenderflow import (
    BidAssessment,
    CriterionScore,
    Opportunity,
    OpportunityStage,
    TenderRegister,
    assessment_to_dict,
    assessment_to_markdown,
    score_template,
    standard_qualification_template,
)


def make_opportunity(identifier: str = "OPP-1", reference: str = "RFQ-1") -> Opportunity:
    return Opportunity(
        opportunity_id=identifier, title="Inspection services", client="Client A",
        reference=reference, scope_summary="Inspection and reporting",
        submission_deadline=date(2026, 8, 15), identified_on=date(2026, 7, 1),
        estimated_value=Decimal("125000"),
    )


def make_assessment(identifier: str = "OPP-1") -> BidAssessment:
    return BidAssessment(
        opportunity_id=identifier,
        criteria=(CriterionScore("Technical fit", Decimal("2"), 5, "Relevant experience"),
                  CriterionScore("Capacity", Decimal("1"), 4, "Resources available")),
        threshold=Decimal("70"),
    )


def test_register_rejects_duplicate_ids_and_references() -> None:
    register = TenderRegister((make_opportunity(),))
    with pytest.raises(ValueError, match="Duplicate opportunity_id"):
        register.add(make_opportunity())
    with pytest.raises(ValueError, match="Duplicate tender reference"):
        register.add(make_opportunity("OPP-2", "rfq-1"))


def test_register_filters_and_transitions() -> None:
    register = TenderRegister((make_opportunity(), make_opportunity("OPP-2", "RFQ-2")))
    assert len(register.list(client="client a")) == 2
    updated = register.transition("OPP-1", OpportunityStage.QUALIFYING)
    assert updated.stage == OpportunityStage.QUALIFYING
    assert len(register.list(stage=OpportunityStage.QUALIFYING)) == 1


def test_replace_cannot_bypass_stage_transition_rules() -> None:
    register = TenderRegister((make_opportunity(),))
    original = make_opportunity()
    submitted = Opportunity(
        opportunity_id=original.opportunity_id, title=original.title,
        client=original.client, reference=original.reference,
        scope_summary=original.scope_summary,
        submission_deadline=original.submission_deadline,
        identified_on=original.identified_on, stage=OpportunityStage.SUBMITTED,
        estimated_value=original.estimated_value, currency=original.currency,
    )
    with pytest.raises(ValueError, match="Use transition"):
        register.replace(submitted)


def test_due_soon_uses_explicit_date_window() -> None:
    opportunity = make_opportunity()
    revised = Opportunity(
        opportunity_id=opportunity.opportunity_id, title=opportunity.title,
        client=opportunity.client, reference=opportunity.reference,
        scope_summary=opportunity.scope_summary, submission_deadline=date(2026, 8, 10),
        identified_on=opportunity.identified_on, estimated_value=opportunity.estimated_value,
    )
    register = TenderRegister((revised,))
    assert len(register.due_soon(as_of=date(2026, 8, 1), within_days=14)) == 1
    with pytest.raises(ValueError, match="cannot be negative"):
        register.due_soon(as_of=date(2026, 8, 1), within_days=-1)


def test_pipeline_summary_groups_values_by_currency() -> None:
    second = Opportunity(
        opportunity_id="OPP-2", title="Audit", client="Client B", reference="RFQ-2",
        scope_summary="Audit", submission_deadline=date(2026, 9, 1),
        identified_on=date(2026, 7, 1), estimated_value=Decimal("50"), currency="USD",
    )
    summary = TenderRegister((make_opportunity(), second)).pipeline_summary()
    assert summary["estimated_value_by_currency"] == {"SAR": "125000", "USD": "50"}


def test_template_and_decision_reports() -> None:
    template = standard_qualification_template()
    assert sum((weight for _, weight in template), Decimal("0")) == Decimal("100")
    criteria = score_template({name: (4, "Evidence reviewed") for name, _ in template})
    assessment = BidAssessment("OPP-1", criteria, Decimal("70"))
    opportunity = make_opportunity()
    data = assessment_to_dict(opportunity, assessment)
    assert data["recommendation"] == "go"
    report = assessment_to_markdown(opportunity, assessment)
    assert "Bid decision: Inspection services" in report
    assert "Evidence reviewed" in report


def test_report_rejects_mismatched_assessment() -> None:
    with pytest.raises(ValueError, match="IDs must match"):
        assessment_to_dict(make_opportunity(), make_assessment("OTHER"))
