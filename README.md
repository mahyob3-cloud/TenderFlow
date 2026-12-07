# TenderFlow

A lightweight, auditable tender qualification and bid/no-bid decision toolkit.

TenderFlow helps teams structure opportunity records, evaluate bid fit, and track lifecycle status. It is designed for user-entered tender data; it does not scrape portals, store credentials, or imply that a score replaces commercial judgment.

## Features
- Opportunity records with client, reference, scope, estimated value, and key dates
- Explicit bid lifecycle transitions, including guarded register updates
- Weighted 1–5 qualification scoring with configurable organization thresholds
- Reusable starter qualification criteria (editable weights; not an industry standard)
- In-memory tender register with duplicate detection and client/stage filtering
- Submission deadlines due within a caller-defined window
- Pipeline counts and estimated values grouped by currency
- JSON-compatible and Markdown bid decision reports with criterion rationales
- Immutable domain records and input validation

## Quick start
```bash
python -m pip install -e ".[dev]"
pytest
```

## Example
```python
from datetime import date
from decimal import Decimal

from tenderflow import (
    BidAssessment, CriterionScore, Opportunity, TenderRegister,
    assessment_to_markdown,
)

opportunity = Opportunity(
    opportunity_id="OPP-001",
    title="Industrial inspection services",
    client="Example Client",
    reference="RFQ-001",
    scope_summary="Inspection and reporting services",
    submission_deadline=date(2026, 8, 30),
    identified_on=date(2026, 7, 1),
    estimated_value=Decimal("250000"),
)
assessment = BidAssessment(
    opportunity_id=opportunity.opportunity_id,
    criteria=(
        CriterionScore("Technical fit", Decimal("2"), 5, "Relevant scope experience"),
        CriterionScore("Capacity", Decimal("1"), 4, "Resources are available"),
    ),
    threshold=Decimal("70"),
)

register = TenderRegister((opportunity,))
print(register.pipeline_summary())
print(assessment_to_markdown(opportunity, assessment))
```

## Scoring
Each criterion has a weight and a score from 1 to 5. The weighted score is normalized to a 0–100 scale. A threshold is supplied by the organization; TenderFlow does not prescribe a universal bid threshold. The starter template is only an editable example and should be adapted to the organization, tender type, and risk appetite.

## Decision reports
`assessment_to_dict()` returns JSON-compatible data suitable for `json.dumps()`. `assessment_to_markdown()` creates a portable report containing opportunity details, the score, threshold, recommendation, and criterion rationales. The report is a decision-support record, not an approval or legal review.

## Limitations
This remains a Python domain library, not a hosted tender portal, CRM, database, pricing engine, document repository, or approval workflow. The register is in-memory and data is lost when the process exits. Users are responsible for verifying tender requirements, deadlines, eligibility, contractual terms, and commercial assumptions.

MIT licensed.
