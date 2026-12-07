"""Portable decision-report serialization."""

from decimal import Decimal

from tenderflow.models import BidAssessment, Opportunity


def assessment_to_dict(
    opportunity: Opportunity, assessment: BidAssessment
) -> dict[str, object]:
    if opportunity.opportunity_id != assessment.opportunity_id:
        raise ValueError("assessment and opportunity IDs must match")
    score = assessment.weighted_score.quantize(Decimal("0.01"))
    criteria = [
        {
            "name": item.name,
            "weight": str(item.weight),
            "score": item.score,
            "rationale": item.rationale,
        }
        for item in assessment.criteria
    ]
    estimated_value = (
        str(opportunity.estimated_value)
        if opportunity.estimated_value is not None
        else None
    )
    return {
        "opportunity_id": opportunity.opportunity_id,
        "title": opportunity.title,
        "client": opportunity.client,
        "reference": opportunity.reference,
        "scope_summary": opportunity.scope_summary,
        "submission_deadline": opportunity.submission_deadline.isoformat(),
        "stage": opportunity.stage.value,
        "estimated_value": estimated_value,
        "currency": opportunity.currency,
        "weighted_score": str(score),
        "threshold": str(assessment.threshold),
        "recommendation": assessment.recommendation,
        "criteria": criteria,
    }


def assessment_to_markdown(
    opportunity: Opportunity, assessment: BidAssessment
) -> str:
    data = assessment_to_dict(opportunity, assessment)
    title = data["title"]
    client = data["client"]
    reference = data["reference"]
    deadline = data["submission_deadline"]
    stage = data["stage"]
    value = data["estimated_value"] or "Not provided"
    currency = data["currency"]
    score = data["weighted_score"]
    threshold = data["threshold"]
    recommendation = str(data["recommendation"]).upper()
    lines = [
        f"# Bid decision: {title}",
        "",
        f"- **Client:** {client}",
        f"- **Tender reference:** {reference}",
        f"- **Submission deadline:** {deadline}",
        f"- **Stage:** {stage}",
        f"- **Estimated value:** {value} {currency}",
        "",
        "## Qualification result",
        "",
        f"- **Weighted score:** {score}/100",
        f"- **Organization threshold:** {threshold}/100",
        f"- **Recommendation:** {recommendation}",
        "",
        "## Evaluation criteria",
        "",
        "| Criterion | Weight | Score (1–5) | Rationale |",
        "|---|---:|---:|---|",
    ]
    for item in data["criteria"]:
        name = str(item["name"]).replace("|", "\\|")
        rationale = str(item["rationale"]).replace("|", "\\|").replace("\\n", " ")
        weight = item["weight"]
        item_score = item["score"]
        lines.append(f"| {name} | {weight} | {item_score} | {rationale} |")
    note = (
        "> Decision-support only: verify tender documents, eligibility, contractual terms, "
        "and required management approvals."
    )
    lines.extend(["", note, ""])
    return "\n".join(lines)
