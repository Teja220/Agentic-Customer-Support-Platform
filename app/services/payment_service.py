"""Refund execution service (blueprint sections 22-23, 34).

This is where financial writes actually happen. The agent — and the LLM
behind it — never flips `transaction.refunded = True` directly; every
refund goes through `refund_transaction`, which re-validates ownership,
enforces idempotency, and only then calls the (mocked) payment gateway.

Even if the LLM hallucinates or is prompt-injected into proposing an
oversized or unauthorized refund, this module is the backstop that rejects
it deterministically.
"""

import random
import uuid

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

from app.config import get_settings
from app.database.connection import session_scope
from app.database.models import Refund, Transaction


class AuthorizationError(Exception):
    """The transaction does not belong to the authenticated customer."""


class InvalidTransactionError(Exception):
    """The transaction does not exist or is not in a refundable state."""


class InvalidRefundAmountError(Exception):
    """The requested refund amount exceeds the original transaction amount."""


class AlreadyRefundedError(Exception):
    """The transaction has already been refunded — no new refund is created."""

    def __init__(self, existing_refund: dict):
        super().__init__("Transaction already refunded")
        self.existing_refund = existing_refund


class PaymentGatewayError(Exception):
    """The (mocked) payment gateway failed after all retries."""


def _serialize_refund(refund: Refund) -> dict:
    return {
        "refund_id": refund.refund_id,
        "transaction_id": refund.transaction_id,
        "amount": float(refund.amount),
        "status": refund.status,
        "approved_by": refund.approved_by,
    }


class MockPaymentGateway:
    """Stands in for a real payment processor (Stripe/Razorpay/etc.).

    Failure is injected via PAYMENT_GATEWAY_FAILURE_RATE so the
    retry -> escalation path (blueprint section 34) can be demoed on demand
    without needing a real flaky dependency.
    """

    class TransientError(Exception):
        pass

    def refund(self, transaction_id: str, amount: float, idempotency_key: str) -> str:
        settings = get_settings()
        if random.random() < settings.payment_gateway_failure_rate:
            raise MockPaymentGateway.TransientError(
                f"Gateway timeout while refunding {transaction_id}"
            )
        return f"REF-{uuid.uuid4().hex[:8].upper()}"


_gateway = MockPaymentGateway()


@retry(
    retry=retry_if_exception_type(MockPaymentGateway.TransientError),
    stop=stop_after_attempt(3),
    wait=wait_fixed(0.2),
    reraise=True,
)
def _call_gateway(transaction_id: str, amount: float, idempotency_key: str) -> str:
    return _gateway.refund(transaction_id, amount, idempotency_key)


def refund_transaction(
    authenticated_customer_id: str,
    transaction_id: str,
    amount: float,
    conversation_id: str,
    reason: str = "",
    approved_by: str | None = None,
) -> dict:
    idempotency_key = f"refund:{transaction_id}:{conversation_id}"

    with session_scope() as session:
        transaction = session.get(Transaction, transaction_id)

        if not transaction:
            raise InvalidTransactionError(f"Transaction {transaction_id} not found")

        # Authorization: re-checked here even though the graph should never
        # reach this point with a mismatched customer id.
        if transaction.customer_id != authenticated_customer_id:
            raise AuthorizationError(
                f"Transaction {transaction_id} does not belong to {authenticated_customer_id}"
            )

        # Idempotent replay: the exact same (transaction, conversation) retrying
        # after e.g. a network timeout gets back the original refund.
        existing_by_key = (
            session.query(Refund).filter_by(idempotency_key=idempotency_key).first()
        )
        if existing_by_key:
            return _serialize_refund(existing_by_key)

        # Already refunded under a different key (e.g. a later, unrelated
        # request) — hard stop, never issue a second refund for one transaction.
        if transaction.refunded:
            existing = (
                session.query(Refund)
                .filter_by(transaction_id=transaction_id)
                .order_by(Refund.created_at.desc())
                .first()
            )
            raise AlreadyRefundedError(
                existing_refund=_serialize_refund(existing) if existing else {}
            )

        if transaction.status != "SUCCESS":
            raise InvalidTransactionError(
                f"Transaction {transaction_id} is not in a refundable state "
                f"(status={transaction.status})"
            )

        if amount > float(transaction.amount):
            raise InvalidRefundAmountError(
                f"Refund amount {amount} exceeds transaction amount {transaction.amount}"
            )

        try:
            gateway_refund_id = _call_gateway(transaction_id, amount, idempotency_key)
        except MockPaymentGateway.TransientError as exc:
            raise PaymentGatewayError(str(exc)) from exc

        refund = Refund(
            refund_id=gateway_refund_id,
            transaction_id=transaction_id,
            customer_id=authenticated_customer_id,
            amount=amount,
            reason=reason,
            status="SUCCESS",
            idempotency_key=idempotency_key,
            approved_by=approved_by,
        )
        session.add(refund)
        transaction.refunded = True

        session.flush()
        return _serialize_refund(refund)
