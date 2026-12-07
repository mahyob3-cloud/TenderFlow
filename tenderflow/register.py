"""In-memory opportunity register and portfolio summaries."""

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from tenderflow.models import Opportunity, OpportunityStage


class TenderRegister:
    """Small in-memory register; persistence is intentionally left to applications."""

    def __init__(self, opportunities: tuple[Opportunity, ...] = ()) -> None:
        self._items: dict[str, Opportunity] = {}
        for opportunity in opportunities:
            self.add(opportunity)

    def add(self, opportunity: Opportunity) -> None:
        if opportunity.opportunity_id in self._items:
            raise ValueError(f"Duplicate opportunity_id: {opportunity.opportunity_id}")
        if any(item.reference.casefold() == opportunity.reference.casefold() for item in self._items.values()):
            raise ValueError(f"Duplicate tender reference: {opportunity.reference}")
        self._items[opportunity.opportunity_id] = opportunity

    def get(self, opportunity_id: str) -> Opportunity:
        try:
            return self._items[opportunity_id]
        except KeyError as exc:
            raise KeyError(f"Unknown opportunity_id: {opportunity_id}") from exc

    def replace(self, opportunity: Opportunity) -> None:
        if opportunity.opportunity_id not in self._items:
            raise KeyError(f"Unknown opportunity_id: {opportunity.opportunity_id}")
        if any(item.opportunity_id != opportunity.opportunity_id and item.reference.casefold() == opportunity.reference.casefold() for item in self._items.values()):
            raise ValueError(f"Duplicate tender reference: {opportunity.reference}")
        self._items[opportunity.opportunity_id] = opportunity

    def list(self, *, stage: OpportunityStage | None = None, client: str | None = None) -> tuple[Opportunity, ...]:
        items = self._items.values()
        if stage is not None:
            items = (item for item in items if item.stage == stage)
        if client is not None:
            items = (item for item in items if item.client.casefold() == client.casefold())
        return tuple(sorted(items, key=lambda item: (item.submission_deadline, item.title.casefold())))

    def due_soon(self, *, as_of: date, within_days: int = 14) -> tuple[Opportunity, ...]:
        if within_days < 0:
            raise ValueError("within_days cannot be negative")
        end_date = as_of + timedelta(days=within_days)
        terminal = {OpportunityStage.WON, OpportunityStage.LOST, OpportunityStage.NO_BID}
        return tuple(item for item in self.list() if item.stage not in terminal and as_of <= item.submission_deadline <= end_date)

    def pipeline_summary(self) -> dict[str, object]:
        counts = Counter(item.stage.value for item in self._items.values())
        active = [item for item in self._items.values() if item.stage not in {OpportunityStage.WON, OpportunityStage.LOST, OpportunityStage.NO_BID}]
        known_values = [item.estimated_value for item in active if item.estimated_value is not None]
        currencies = {item.currency for item in known_values and active if item.estimated_value is not None}
        return {
            "total_opportunities": len(self._items),
            "stage_counts": {stage.value: counts.get(stage.value, 0) for stage in OpportunityStage},
            "active_opportunities": len(active),
            "known_estimated_value": sum(known_values, Decimal("0")),
            "valued_opportunities": len(known_values),
            "unvalued_opportunities": len(active) - len(known_values),
            "currencies": sorted(currencies),
        }
