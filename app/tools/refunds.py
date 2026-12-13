"""Refund tool (blueprint sections 11, 22).

The tool is a thin wrapper — all authorization, idempotency and validity
rules live in app/services/payment_service.py so they apply no matter what
the LLM asks for. This tool is intentionally absent from the fraud
workflow's toolset (blueprint section 37): capability restriction, not a
prompt instruction, is what actually prevents a fraud-flagged conversation
from issuing a refund.
"""

from langchain_core.tools import tool

from app.services import payment_service
from app.services.payment_service import (
    AlreadyRefundedError,
    AuthorizationError,
    InvalidRefundAmountError,
    InvalidTransactionError,
    PaymentGatewayError,
)


@tool
def create_refund(
    authenticated_customer_id: str,
    transaction_id: str,
    amount: float,
    conversation_id: str,
    reason: str = "",
    approved_by: str = "",
) -> dict:
    """Issue a refund for a transaction owned by the authenticated customer.

    Idempotent per (transaction_id, conversation_id) — retrying this call
    with the same arguments returns the original refund instead of creating
    a second one.
    """

    try:
        refund = payment_service.refund_transaction(
            authenticated_customer_id=authenticated_customer_id,
            transaction_id=transaction_id,
            amount=amount,
            conversation_id=conversation_id,
            reason=reason,
            approved_by=approved_by or None,
        )
        return {"success": True, **refund}
    except AuthorizationError:
        return {"success": False, "error": "authorization_denied"}
    except AlreadyRefundedError as exc:
        return {"success": True, "already_refunded": True, **exc.existing_refund}
    except InvalidTransactionError:
        return {"success": False, "error": "invalid_transaction"}
    except InvalidRefundAmountError:
        return {"success": False, "error": "invalid_refund_amount"}
    except PaymentGatewayError:
        return {"success": False, "error": "gateway_unavailable"}
