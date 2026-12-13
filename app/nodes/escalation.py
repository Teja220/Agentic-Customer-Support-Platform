"""Escalation node — handles three distinct entry paths (blueprint sections
25, 34, 37):

1. Fraud (routed directly from classify, per route_category) — gather
   transaction facts, cite fraud policy, open a priority ticket. The
   fraud workflow never has access to create_refund, so there's no risk
   of this path accidentally moving money (section 37).
2. High-risk billing/order actions (routed from risk_node) — the amount
   or situation exceeds what any human-in-the-loop approval should rubber
   -stamp; open a ticket for senior support instead of an approval prompt.
3. Execution/verification failure (routed from verify_node) — the write
   either failed outright or couldn't be independently confirmed; open a
   recovery ticket rather than telling the customer it succeeded
   (section 34).
"""

from app.graph.state import SupportState
from app.rag.retriever import retrieve_policy
from app.services import audit
from app.tools.tickets import create_ticket_record
from app.tools.transactions import get_recent_transactions_record

FRAUD_CRITICAL_THRESHOLD = 25000.0


def _escalate_fraud(state: SupportState) -> dict:
    customer_id = state["customer_id"]
    transactions = get_recent_transactions_record(customer_id)
    documents = retrieve_policy("fraud unrecognized transaction policy", k=2)

    max_amount = max((tx["amount"] for tx in transactions), default=0.0)
    priority = "critical" if max_amount > FRAUD_CRITICAL_THRESHOLD else "high"

    messages = state.get("messages", [])
    description = getattr(messages[-1], "content", "") if messages else "Suspected fraud."

    ticket = create_ticket_record(
        customer_id=customer_id,
        category="fraud",
        priority=priority,
        description=description,
    )

    return {
        "transactions": transactions,
        "retrieved_documents": documents,
        "ticket": ticket,
        "resolution_status": "escalated",
    }


def _escalate_risk(state: SupportState) -> dict:
    action = state.get("proposed_action", {})
    ticket = create_ticket_record(
        customer_id=state["customer_id"],
        category=state.get("category", "billing"),
        priority="high",
        description=(
            f"High-risk {action.get('action')} proposed "
            f"(amount={action.get('amount')}, reason={state.get('decision_reason')}). "
            "Needs senior support review."
        ),
    )
    return {"ticket": ticket, "resolution_status": "escalated"}


def _escalate_failed_execution(state: SupportState) -> dict:
    action = state.get("proposed_action", {})
    execution_result = state.get("execution_result", {})
    ticket = create_ticket_record(
        customer_id=state["customer_id"],
        category=state.get("category", "billing"),
        priority="high",
        description=(
            f"Automated {action.get('action')} could not be verified "
            f"(execution_result={execution_result}). Needs manual recovery."
        ),
    )
    return {"ticket": ticket, "resolution_status": "escalated"}


def escalation_node(state: SupportState) -> dict:
    verification_result = state.get("verification_result")

    if state.get("category") == "fraud" and not state.get("proposed_action"):
        updates = _escalate_fraud(state)
    elif verification_result is not None and not verification_result.get("verified"):
        updates = _escalate_failed_execution(state)
    else:
        updates = _escalate_risk(state)

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.ESCALATED,
        action=state.get("proposed_action", {}).get("action"),
        details={"ticket": updates.get("ticket")},
    )

    return updates
