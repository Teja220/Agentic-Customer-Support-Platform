"""Risk node (blueprint section 20) — deterministic, no LLM call.

Takes the LLM's ProposedAction as an untrusted input and decides, purely
in code, whether it can run automatically, needs human approval, or must
be escalated outright.
"""

from app.graph.schemas import ProposedAction, RiskDecision
from app.graph.state import SupportState
from app.services import audit, risk_engine

# Actions that don't change any account/financial state skip risk
# evaluation entirely — there's nothing for the risk engine to gate.
NON_ACTIONABLE = {"reject", "request_information", "no_action"}


def risk_node(state: SupportState) -> dict:
    proposed = state["proposed_action"]
    action = proposed["action"]
    proposed_action_model = ProposedAction(**proposed)

    if action == "escalate":
        # The decision node already decided this needs a human — honor that
        # structurally rather than re-deriving it from amount thresholds.
        risk = RiskDecision(
            level="high",
            requires_approval=True,
            reason="Decision node proposed escalation.",
        )
    elif action == "refund":
        risk = risk_engine.evaluate_refund_risk(proposed_action_model, state.get("category"))
    elif action == "cancel_order":
        risk = risk_engine.evaluate_order_cancellation_risk(
            proposed_action_model, state.get("category")
        )
    elif action in NON_ACTIONABLE:
        risk = RiskDecision(
            level="low",
            requires_approval=False,
            reason="No state-changing action proposed.",
        )
    else:
        # Defensive default: never let an unrecognized action slip through
        # as automatically executable.
        risk = RiskDecision(
            level="high",
            requires_approval=True,
            reason=f"Unrecognized proposed action '{action}' requires human review.",
        )

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.RISK_EVALUATED,
        action=action,
        details={"level": risk.level, "requires_approval": risk.requires_approval, "reason": risk.reason},
    )

    return {
        "risk_level": risk.level,
        "requires_approval": risk.requires_approval,
        "risk_reason": risk.reason,
    }
