"""Verification node (blueprint section 24).

Deliberately re-queries the database instead of trusting execute_node's
return value at face value — catches the case where the gateway reported
success but the write didn't actually land, or vice versa.
"""

from app.database.connection import session_scope
from app.database.models import Order, Refund, Transaction
from app.graph.state import SupportState
from app.nodes.execute import PASS_THROUGH_ACTIONS
from app.services import audit


def _verify_refund(transaction_id: str) -> bool:
    with session_scope() as session:
        transaction = session.get(Transaction, transaction_id)
        refund = (
            session.query(Refund)
            .filter_by(transaction_id=transaction_id)
            .order_by(Refund.created_at.desc())
            .first()
        )
        return bool(transaction and transaction.refunded and refund and refund.status == "SUCCESS")


def _verify_cancellation(order_id: str) -> bool:
    with session_scope() as session:
        order = session.get(Order, order_id)
        return bool(order and order.order_status == "CANCELLED")


def verify_node(state: SupportState) -> dict:
    action = state["proposed_action"]
    action_type = action["action"]
    execution_result = state.get("execution_result", {})

    if action_type in PASS_THROUGH_ACTIONS:
        verified = True
    elif action_type == "refund":
        verified = bool(execution_result.get("success")) and _verify_refund(
            action["transaction_id"]
        )
    elif action_type == "cancel_order":
        verified = bool(execution_result.get("success")) and _verify_cancellation(
            action["order_id"]
        )
    else:
        verified = False

    result = {"verified": verified}

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.ACTION_VERIFICATION,
        action=action_type,
        details=result,
    )

    return {"verification_result": result}
