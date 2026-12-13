"""Conditional-edge functions (blueprint sections 10, 25, 26, 36).

Kept as small, pure, deterministic functions — this is exactly the kind of
logic that should be plain Python rather than another LLM call.
"""

from app.config import get_settings
from app.graph.state import SupportState


def route_after_guardrails(state: SupportState) -> str:
    return "blocked" if state.get("blocked") else "continue"


def route_category(state: SupportState) -> str:
    settings = get_settings()

    if state.get("category") == "fraud":
        # Fraud always escalates immediately — it never touches the
        # billing/orders/decision/risk pipeline (blueprint section 37).
        return "fraud_escalation"

    if state.get("intent_confidence", 0.0) < settings.intent_confidence_threshold:
        return "clarification"

    routes = {
        "billing": "billing",
        "order": "orders",
        "technical": "technical",
        "general": "general",
    }
    return routes.get(state.get("category"), "general")


def route_after_orders(state: SupportState) -> str:
    """Order status is read-only and terminates immediately; cancellation is
    a write operation that still needs policy grounding + risk evaluation
    (blueprint section 36).
    """

    if state.get("subcategory") == "cancel_order":
        return "retrieve_policy"
    return "response"


def route_after_retrieve_policy(state: SupportState) -> str:
    """Technical support is informational — it stops after retrieval instead
    of entering the decision/risk pipeline, which exists for actions that
    change account/financial state.
    """

    if state.get("category") == "technical":
        return "response"
    return "decision"


def route_risk(state: SupportState) -> str:
    level = state.get("risk_level", "high")

    if level == "low":
        return "execute"
    if level == "medium":
        return "approval"
    return "escalate"


def route_after_approval(state: SupportState) -> str:
    return "execute" if state.get("approval_status") == "approved" else "response"


def route_after_verify(state: SupportState) -> str:
    verified = bool(state.get("verification_result", {}).get("verified"))
    return "response" if verified else "escalate"
