"""Subscription lookup tool."""

from langchain_core.tools import tool

from app.database.connection import session_scope
from app.database.models import Subscription


def check_subscription_record(customer_id: str) -> dict:
    with session_scope() as session:
        subscription = (
            session.query(Subscription)
            .filter(Subscription.customer_id == customer_id)
            .order_by(Subscription.started_at.desc())
            .first()
        )

        if not subscription:
            return {"found": False}

        return {
            "found": True,
            "subscription_id": subscription.subscription_id,
            "plan": subscription.plan,
            "amount": float(subscription.amount) if subscription.amount is not None else None,
            "currency": subscription.currency,
            "status": subscription.status,
            "next_billing_date": (
                subscription.next_billing_date.isoformat()
                if subscription.next_billing_date
                else None
            ),
        }


@tool
def check_subscription(customer_id: str) -> dict:
    """Retrieve the authenticated customer's current subscription status and plan."""

    return check_subscription_record(customer_id)
