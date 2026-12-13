"""Deterministic risk engine (blueprint section 20).

The LLM's ProposedAction is only ever a recommendation. This module is the
code that actually decides whether an action can proceed automatically or
needs a human — it never calls the LLM.
"""

from app.config import get_settings
from app.graph.schemas import ProposedAction, RiskDecision


def evaluate_refund_risk(action: ProposedAction, category: str) -> RiskDecision:
    settings = get_settings()

    if category == "fraud":
        return RiskDecision(
            level="high",
            requires_approval=True,
            reason="Suspected fraud — always routed to a human.",
        )

    amount = action.amount or 0

    if amount > settings.refund_escalation_limit:
        return RiskDecision(
            level="high",
            requires_approval=True,
            reason=f"Refund exceeds escalation limit of {settings.refund_escalation_limit:.0f}.",
        )

    if amount > settings.refund_auto_approve_limit:
        return RiskDecision(
            level="medium",
            requires_approval=True,
            reason=(
                f"Refund exceeds automatic-approval limit of "
                f"{settings.refund_auto_approve_limit:.0f}; human approval required."
            ),
        )

    return RiskDecision(
        level="low",
        requires_approval=False,
        reason="Within autonomous refund limit.",
    )


def evaluate_order_cancellation_risk(action: ProposedAction, category: str) -> RiskDecision:
    """Order cancellations are lower-stakes than refunds — no money leaves the
    business, so a lower bar for automatic execution is reasonable. Still
    escalate anything routed through the fraud category.
    """

    if category == "fraud":
        return RiskDecision(
            level="high",
            requires_approval=True,
            reason="Suspected fraud — always routed to a human.",
        )

    return RiskDecision(
        level="low",
        requires_approval=False,
        reason="Order cancellations do not move funds and can proceed automatically "
        "once eligibility is confirmed.",
    )
