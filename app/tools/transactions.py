"""Transaction lookup + deterministic duplicate detection (blueprint sections 13-14).

Duplicate detection is plain Python, not an LLM call: matching amounts,
timestamps and identifiers is arithmetic/comparison the model should never
be trusted to get exactly right.
"""

from datetime import datetime, timedelta

from dateutil.parser import parse as parse_datetime
from langchain_core.tools import tool

from app.database.connection import session_scope
from app.database.models import Transaction

DUPLICATE_WINDOW_SECONDS = 600  # 10 minutes, per knowledge_base/duplicate_payment.md


def _serialize(tx: Transaction) -> dict:
    return {
        "transaction_id": tx.transaction_id,
        "amount": float(tx.amount),
        "currency": tx.currency,
        "subscription_id": tx.subscription_id,
        "status": tx.status,
        "created_at": tx.created_at.isoformat(),
        "refunded": tx.refunded,
    }


def get_recent_transactions_record(customer_id: str, days: int = 30) -> list[dict]:
    cutoff = datetime.utcnow() - timedelta(days=days)

    with session_scope() as session:
        transactions = (
            session.query(Transaction)
            .filter(Transaction.customer_id == customer_id)
            .filter(Transaction.created_at >= cutoff)
            .order_by(Transaction.created_at.asc())
            .all()
        )
        return [_serialize(tx) for tx in transactions]


def find_duplicates(transactions: list[dict]) -> list[tuple[dict, dict]]:
    """Pure, deterministic pairwise duplicate detection.

    A pair is a duplicate when both transactions: belong to the same
    subscription, share the same amount, both succeeded, and occurred
    within DUPLICATE_WINDOW_SECONDS of each other. Neither having been
    refunded yet is checked separately by the caller/policy, not here.
    """

    duplicates: list[tuple[dict, dict]] = []

    for i, first in enumerate(transactions):
        for second in transactions[i + 1 :]:
            same_amount = first["amount"] == second["amount"]
            same_subscription = first["subscription_id"] == second["subscription_id"]
            both_success = first["status"] == "SUCCESS" and second["status"] == "SUCCESS"

            time_delta = abs(
                parse_datetime(first["created_at"]) - parse_datetime(second["created_at"])
            )
            close_together = time_delta.total_seconds() <= DUPLICATE_WINDOW_SECONDS

            if same_amount and same_subscription and both_success and close_together:
                duplicates.append((first, second))

    return duplicates


@tool
def get_recent_transactions(customer_id: str, days: int = 30) -> list[dict]:
    """Retrieve the authenticated customer's transactions from the last N days."""

    return get_recent_transactions_record(customer_id, days)


@tool
def detect_duplicate_transactions(customer_id: str, days: int = 30) -> dict:
    """Deterministically check the authenticated customer's recent transactions
    for likely duplicate charges (same subscription, amount, both successful,
    within a 10-minute window).
    """

    transactions = get_recent_transactions_record(customer_id, days)
    duplicates = find_duplicates(transactions)

    return {
        "duplicate_found": len(duplicates) > 0,
        "pairs": [
            {"first": first, "second": second} for first, second in duplicates
        ],
        "transactions_checked": len(transactions),
    }
