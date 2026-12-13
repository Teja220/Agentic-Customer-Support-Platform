"""Orders tool/agent node (blueprint section 36).

Same domain, two very different workflows: a status lookup is read-only
and terminates immediately (see route_after_orders); a cancellation is a
write operation that still has to pass through policy + risk like a
refund does.

Order ids are extracted from the message deterministically (regex), never
guessed by an LLM — if none is found we fall back to the customer's most
recent order.
"""

import re

from app.graph.state import SupportState
from app.tools.orders import (
    check_cancellation_eligibility_record,
    get_latest_order_record,
    get_order_record,
)

ORDER_ID_PATTERN = re.compile(r"\bORD\d{3,}\b", re.IGNORECASE)


def _extract_order_id(text: str) -> str | None:
    match = ORDER_ID_PATTERN.search(text or "")
    return match.group(0).upper() if match else None


def orders_node(state: SupportState) -> dict:
    customer_id = state["customer_id"]
    messages = state.get("messages", [])
    last_text = getattr(messages[-1], "content", "") if messages else ""

    order_id = _extract_order_id(last_text)
    order = (
        get_order_record(customer_id, order_id) if order_id else get_latest_order_record(customer_id)
    )

    updates: dict = {"order": order}

    if state.get("subcategory") == "cancel_order":
        if order.get("found"):
            updates["cancellation_eligibility"] = check_cancellation_eligibility_record(
                customer_id, order["order_id"]
            )
        else:
            updates["cancellation_eligibility"] = {
                "found": False,
                "eligible": False,
                "reason": "No matching order found for this customer.",
            }

    return updates
