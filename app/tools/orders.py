"""Order lookup + cancellation-eligibility tools (blueprint sections 11, 36)."""

from langchain_core.tools import tool

from app.database.connection import session_scope
from app.database.models import Order

# Orders can only be cancelled before they've left the warehouse.
CANCELLABLE_STATUSES = {"PROCESSING", "CONFIRMED"}


def _serialize(order: Order) -> dict:
    return {
        "found": True,
        "order_id": order.order_id,
        "product_name": order.product_name,
        "amount": float(order.amount) if order.amount is not None else None,
        "order_status": order.order_status,
        "shipping_status": order.shipping_status,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "expected_delivery": (
            order.expected_delivery.isoformat() if order.expected_delivery else None
        ),
    }


def get_latest_order_record(customer_id: str) -> dict:
    """Fallback used when the customer's message doesn't name a specific
    order id — returns their most recently placed order.
    """

    with session_scope() as session:
        order = (
            session.query(Order)
            .filter(Order.customer_id == customer_id)
            .order_by(Order.created_at.desc())
            .first()
        )
        if not order:
            return {"found": False}
        return _serialize(order)


def get_order_record(customer_id: str, order_id: str) -> dict:
    with session_scope() as session:
        order = session.get(Order, order_id)

        # An order that exists but belongs to someone else is reported as
        # "not found" rather than leaking its existence/ownership.
        if not order or order.customer_id != customer_id:
            return {"found": False}

        return _serialize(order)


def check_cancellation_eligibility_record(customer_id: str, order_id: str) -> dict:
    order = get_order_record(customer_id, order_id)

    if not order["found"]:
        return {"found": False, "eligible": False, "reason": "Order not found."}

    eligible = order["order_status"] in CANCELLABLE_STATUSES

    reason = (
        "Order has not shipped yet."
        if eligible
        else f"Order is already '{order['order_status']}' and can no longer be cancelled."
    )

    return {"found": True, "eligible": eligible, "reason": reason, "order": order}


@tool
def get_order(customer_id: str, order_id: str) -> dict:
    """Retrieve an order belonging to the authenticated customer."""

    return get_order_record(customer_id, order_id)


@tool
def check_cancellation_eligibility(customer_id: str, order_id: str) -> dict:
    """Deterministically check whether an order can still be cancelled."""

    return check_cancellation_eligibility_record(customer_id, order_id)


@tool
def cancel_order(customer_id: str, order_id: str) -> dict:
    """Cancel an order belonging to the authenticated customer.

    Re-validates ownership and eligibility at execution time via
    app.services.order_service — never trusts state gathered earlier in
    the conversation.
    """

    from app.services import order_service
    from app.services.order_service import OrderAuthorizationError, OrderNotCancellableError

    try:
        result = order_service.cancel_order(customer_id, order_id)
        return {"success": True, **result}
    except OrderAuthorizationError:
        return {"success": False, "error": "authorization_denied"}
    except OrderNotCancellableError:
        return {"success": False, "error": "not_cancellable"}
