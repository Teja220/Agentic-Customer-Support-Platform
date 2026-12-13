"""Human-in-the-loop approval node (blueprint section 21).

Calling interrupt() pauses the graph and the LangGraph checkpointer
persists everything needed to resume later — the API layer surfaces this
as an "awaiting_approval" response, and app/api/approval.py resumes the
graph with Command(resume=...) once a reviewer decides.
"""

from langgraph.types import interrupt

from app.graph.state import SupportState
from app.services import audit


def approval_node(state: SupportState) -> dict:
    action = state["proposed_action"]

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.HUMAN_APPROVAL_REQUESTED,
        action=action.get("action"),
        details={
            "amount": action.get("amount"),
            "transaction_id": action.get("transaction_id"),
            "order_id": action.get("order_id"),
            "risk_level": state.get("risk_level"),
            "reason": action.get("reason"),
        },
    )

    decision = interrupt(
        {
            "type": "approval_request",
            "conversation_id": state.get("conversation_id"),
            "customer_id": state.get("customer_id"),
            "action": action.get("action"),
            "transaction_id": action.get("transaction_id"),
            "order_id": action.get("order_id"),
            "amount": action.get("amount"),
            "reason": action.get("reason"),
            "confidence": state.get("decision_confidence"),
            "risk_level": state.get("risk_level"),
        }
    )

    reviewer = decision.get("reviewer") if isinstance(decision, dict) else None
    approved = isinstance(decision, dict) and decision.get("decision") == "approved"

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.HUMAN_APPROVAL,
        action=action.get("action"),
        details={"decision": "approved" if approved else "rejected", "reviewer": reviewer},
    )

    return {
        "approval_status": "approved" if approved else "rejected",
        "approval_reviewer": reviewer or "",
    }
