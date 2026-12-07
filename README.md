# TenderFlow

A lightweight tender qualification and bid/no-bid decision toolkit for teams that want structured opportunity records, transparent scoring, and a simple local data store.

TenderFlow uses user-entered tender data. It does not scrape portals, store portal credentials, or imply that a score replaces commercial judgment.

## Features

- Opportunity records with client, reference, scope, estimated value, and key dates
- Explicit bid lifecycle transitions with guarded updates
- Weighted 1–5 qualification scoring with organization-defined thresholds
- Editable starter qualification criteria (not an industry standard)
- In-memory register for lightweight scripts and prototypes
- SQLite persistence using only the Python standard library
- Duplicate opportunity ID and case-insensitive tender reference protection in SQLite
- Filtering by stage/client and sorting by submission deadline
- Pipeline summaries, deadline filtering, and estimated values grouped by currency
- JSON-compatible and Markdown bid decision reports with criterion rationales

## Installation

```bash
python -m pip install -e ".[dev]"
pytest
```

## Quick example: persistent register

```python
from datetime import date
from decimal import Decimal

from tenderflow import Opportunity, OpportunityStage, SQLiteTenderStore

opportunity = Opportunity(
    opportunity_id="OPP-001",
    title="Industrial inspection services",
    client="Example Client",
    reference="RFQ-001",
    scope_summary="Inspection and reporting services",
    submission_deadline=date(2027, 3, 30),
    identified_on=date(2026, 12, 1),
    estimated_value=Decimal("250000"),
    currency="SAR",
)

# The database file is created automatically if its parent folder exists
with SQLiteTenderStore("data/tenderflow.sqlite3") as store:
    store.add(opportunity)
    store.transition("OPP-001", OpportunityStage.QUALIFYING)
    print(store.list(stage=OpportunityStage.QUALIFYING))
```

The store also supports `get(opportunity_id)`, `replace(opportunity)`, and `count()`. Use `transition()` for stage changes so the domain lifecycle rules are enforced. A store can also use `":memory:"` for temporary tests or short-lived workflows.

## Qualification scoring

Each criterion has a weight and a score from 1 to 5. The weighted score is normalized to a 0–100 scale. A threshold is supplied by the organization; TenderFlow does not prescribe a universal bid threshold. The starter template is an editable example and should be adapted to the organization, tender type, and risk appetite.

## Decision reports

`assessment_to_dict()` returns JSON-compatible data suitable for `json.dumps()`. `assessment_to_markdown()` creates a portable report containing opportunity details, score, threshold, recommendation, and criterion rationales. The report is a decision-support record, not an approval or legal review.

## Storage and operational notes

SQLite is suitable for a local single-user workflow and small deployments. Back up the database file, restrict filesystem access, and avoid placing it in a public or synchronized folder without an appropriate data-handling review. The current adapter does not provide user authentication, role-based permissions, encryption at rest, attachment storage, or a multi-user web API.

## Limitations

TenderFlow is not a hosted tender portal, CRM, pricing engine, document repository, or approval workflow. It does not integrate with Etimad or private procurement portals. Users remain responsible for verifying tender requirements, eligibility, deadlines, contractual terms, and commercial assumptions.

MIT licensed.
