"""Reusable starter criteria for bid qualification."""

from decimal import Decimal

from tenderflow.models import CriterionScore


def standard_qualification_template() -> tuple[tuple[str, Decimal], ...]:
    """Return editable starter criteria and weights; organizations set their own weights."""
    return (
        ("Technical and scope fit", Decimal("25")),
        ("Eligibility and compliance", Decimal("20")),
        ("Delivery capacity and resources", Decimal("15")),
        ("Commercial viability", Decimal("20")),
        ("Schedule and execution risk", Decimal("10")),
        ("Client and strategic fit", Decimal("10")),
    )


def score_template(scores: dict[str, tuple[int, str]]) -> tuple[CriterionScore, ...]:
    """Build criterion scores from {criterion: (1-5 score, rationale)} inputs."""
    template = dict(standard_qualification_template())
    unknown = set(scores) - set(template)
    if unknown:
        raise ValueError(f"Unknown criteria: {sorted(unknown)}")
    missing = set(template) - set(scores)
    if missing:
        raise ValueError(f"Missing criteria: {sorted(missing)}")
    return tuple(CriterionScore(name, weight, score, rationale) for name, weight in template.items() for score, rationale in [scores[name]])
