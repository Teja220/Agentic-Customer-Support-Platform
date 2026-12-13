"""Order cancellation service — the write-path counterpart to
app/tools/orders.py's read-only get_order/check_cancellation_eligibility.

Mirrors the payment service's shape: re-validate ownership and eligibility
at execution time, never trust that the graph state is still accurate.
"""

from app.database.connection import session_scope
from app.database.models import Order
from app.tools.orders import CANCELLABLE_STATUSES


class OrderAuthorizationError(Exception):
    """The order does not belong to the authenticated customer."""


class OrderNotCancellableError(Exception):
    """The order has already shipped/completed/been cancelled."""


def cancel_order(authenticated_customer_id: str, order_id: str) -> dict:
    with session_scope() as session:
        order = session.get(Order, order_id)

        if not order or order.customer_id != authenticated_customer_id:
            raise OrderAuthorizationError(
                f"Order {order_id} does not belong to {authenticated_customer_id}"
            )

        if order.order_status not in CANCELLABLE_STATUSES:
            raise OrderNotCancellableError(
                f"Order {order_id} is '{order.order_status}' and can no longer be cancelled"
            )

        order.order_status = "CANCELLED"
        order.shipping_status = "CANCELLED"

        session.flush()
        return {
            "order_id": order.order_id,
            "order_status": order.order_status,
            "shipping_status": order.shipping_status,
        }
