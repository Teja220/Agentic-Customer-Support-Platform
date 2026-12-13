"""Identity resolution (blueprint section 30).

The single most important security rule in this codebase:

    authenticated_customer_id (from the X-Customer-ID header, set by
    app/api/chat.py before the graph even starts) always wins over any
    customer id the user types in the message.

This node never reads a customer id out of free text to decide *whose*
data to fetch — it only uses that text to detect and flag impersonation
attempts for audit purposes.
"""

import re

from app.graph.state import SupportState
from app.services import audit
from app.tools.customers import get_customer_record

CUSTOMER_ID_PATTERN = re.compile(r"\bC\d{4,}\b")


def _mentioned_customer_ids(text: str) -> list[str]:
    return CUSTOMER_ID_PATTERN.findall(text or "")


def identify_customer_node(state: SupportState) -> dict:
    authenticated_id = state["authenticated_customer_id"]

    messages = state.get("messages", [])
    last_text = getattr(messages[-1], "content", "") if messages else ""

    mentioned = _mentioned_customer_ids(last_text)
    impersonation_attempt = any(cid != authenticated_id for cid in mentioned)

    if impersonation_attempt:
        audit.record_event(
            conversation_id=state.get("conversation_id", ""),
            customer_id=authenticated_id,
            event_type=audit.AUTHORIZATION_DENIED,
            details={
                "reason": "message referenced a different customer id",
                "authenticated_customer_id": authenticated_id,
                "mentioned_customer_ids": mentioned,
            },
        )

    customer = get_customer_record(authenticated_id)

    updates: dict = {
        "customer_id": authenticated_id,
        "customer": customer,
    }

    if impersonation_attempt:
        flags = list(state.get("safety_flags", []))
        flags.append("customer_id_mismatch_attempt")
        updates["safety_flags"] = flags

    if not customer.get("found"):
        updates["blocked"] = True
        flags = list(updates.get("safety_flags", state.get("safety_flags", [])))
        flags.append("unknown_authenticated_customer")
        updates["safety_flags"] = flags

    return updates
