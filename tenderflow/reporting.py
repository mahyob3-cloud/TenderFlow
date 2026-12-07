"""Portable decision-report serialization."""

from tenderflow.models import BidAssessment, Opportunity


def assessment_to_dict(opportunity: Opportunity, assessment: BidAssessment) -> dict[str, object]:
    if opportunity.opportunity_id != assessment.opportunity_id:
        raise ValueError("assessment and opportunity IDs must match")
    return {
        "opportunity_id": opportunity.opportunity_id,
        "title": opportunity.title,
        "client": opportunity.client,
        "reference": opportunity.reference,
        "scope_summary": opportunity.scope_summary,
        "submission_deadline": opportunity.submission_deadline.isoformat(),
        "stage": opportunity.stage.value,
        "estimated_value": str(opportunity.estimated_value) if opportunity.estimated_value is not None else None,
        "currency": opportunity.currency,
        "weighted_score": str(assessment.weighted_score.quantize(__import__("decimal").Decimal("0.01"))),
        "threshold": str(assessment.threshold),
        "recommendation": assessment.recommendation,
        "criteria": [
            {"name": item.name, "weight": str(item.weight), "score": item.score, "rationale": item.rationale}
            for item in assessment.criteria
        ],
    }


def assessment_to_markdown(opportunity: Opportunity, assessment: BidAssessment) -> str:
    data = assessment_to_dict(opportunity, assessment)
    lines = [
        f"# Bid decision: {data["title"]}",
        "",
        f"- **Client:** {data["client"]}",
        f"- **Tender reference:** {data["reference"]}",
        f"- **Submission deadline:** {data["submission_deadline"]}",
        f"- **Stage:** {data["stage"]}",
        f"- **Estimated value:** {data["estimated_value"] or "Not provided"} {data["currency"]}",
        "",
        "## Qualification result",
        "",
        f"- **Weighted score:** {data["weighted_score"]}/100",
        f"- **Organization threshold:** {data["threshold"]}/100",
        f"- **Recommendation:** {data["recommendation"].upper()}",
        "",
        "## Evaluation criteria",
        "",
        "| Criterion | Weight | Score (1–5) | Rationale |",
        "|---|---:|---:|---|",
    ]
    for item in data["criteria"]:
        rationale = str(item["rationale"]).replace("|", "\\|").replace("\\n", " ")
        lines.append(f"| {item["name"]} | {item["weight"]} | {item["score"]} | {rationale} |")
    lines.extend(["", "> This is a decision-support record, not a substitute for reviewing the tender documents, eligibility, contractual terms, or management approval.", ""])
    return "\n".join(lines)
