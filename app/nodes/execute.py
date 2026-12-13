"""Execution node (blueprint sections 22, 25).

The only node allowed to call a write tool. Everything upstream (decision,
risk, approval) has only ever produced facts and decisions about a
proposed action — this is where it actually happens, via the same tool
boundary the LLM would use, so every write is authorized/idempotency
-checked exactly once regardless of how it was triggered.
"""

from app.graph.state import SupportState
from app.services import audit
from app.tools.orders import cancel_order
from app.tools.refunds import create_refund

PASS_THROUGH_ACTIONS = {"reject", "request_information", "no_action"}


def execute_node(state: SupportState) -> dict:
    action = state["proposed_action"]
    customer_id = state["customer_id"]
    conversation_id = state.get("conversation_id", "")
    action_type = action["action"]

    if action_type == "refund":
        result = create_refund.invoke(
            {
                "authenticated_customer_id": customer_id,
                "transaction_id": action["transaction_id"],
                "amount": action["amount"],
                "conversation_id": conversation_id,
                "reason": action.get("reason", ""),
                "approved_by": state.get("approval_reviewer", ""),
            }
        )
    elif action_type == "cancel_order":
        result = cancel_order.invoke({"customer_id": customer_id, "order_id": action["order_id"]})
    elif action_type in PASS_THROUGH_ACTIONS:
        result = {"success": True, "action": action_type, "note": "No system action required."}
    else:
        result = {"success": False, "error": f"unhandled_action:{action_type}"}

    audit.record_event(
        conversation_id=conversation_id,
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.ACTION_EXECUTED,
        action=action_type,
        details=result,
    )

    return {"execution_result": result}
