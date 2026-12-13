"""Billing tool/agent node (blueprint section 18).

Gathers facts only — transactions, deterministic duplicate detection,
subscription status. It never proposes or executes a refund; that's the
decision node's and the risk/execute nodes' job respectively.
"""

from app.graph.state import SupportState
from app.tools.subscriptions import check_subscription_record
from app.tools.transactions import find_duplicates, get_recent_transactions_record


def billing_node(state: SupportState) -> dict:
    customer_id = state["customer_id"]

    transactions = get_recent_transactions_record(customer_id)
    duplicates = find_duplicates(transactions)
    subscription = check_subscription_record(customer_id)

    return {
        "transactions": transactions,
        "duplicate_check": {
            "duplicate_found": len(duplicates) > 0,
            "pairs": [{"first": first, "second": second} for first, second in duplicates],
        },
        "subscription": subscription,
    }
