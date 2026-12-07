# TenderFlow

A lightweight, auditable tender qualification and bid/no-bid decision toolkit.

TenderFlow helps teams structure opportunity records, evaluate bid fit, and track lifecycle status. It is designed for user-entered tender data; it does not scrape portals, store credentials, or imply that a score replaces commercial judgment.

## Features
- Opportunity records with client, reference, scope, estimated value, and key dates
- Explicit bid lifecycle transitions
- Weighted 1–5 qualification scoring
- Configurable go/no-go threshold
- Validation of weights, scores, and deadlines
- Immutable records suitable for audit-friendly workflows

## Quick start
```bash
python -m pip install -e ".[dev]"
pytest
```

## Scoring
Each criterion has a weight and a score from 1 to 5. The weighted score is normalized to a 0–100 scale. A threshold is supplied by the organization; TenderFlow does not prescribe a universal bid threshold.

## Limitations
This prototype is a domain library, not a tender portal integration, CRM, pricing engine, legal review, or approval workflow. Users are responsible for verifying tender requirements, deadlines, eligibility, and commercial assumptions.

MIT licensed.
