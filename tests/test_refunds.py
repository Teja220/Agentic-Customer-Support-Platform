"""Refund service tests (blueprint sections 22-23) — the backstop that
protects the system even if the LLM proposes something it shouldn't.

Runs against a real database (see conftest.py) since these are exactly
the invariants that only mean something once persisted state is involved.
"""

import uuid
from datetime import datetime

import pytest

from app.database.connection import session_scope
from app.database.models import Customer, Refund, Transaction
from app.services.payment_service import (
    AlreadyRefundedError,
    AuthorizationError,
    InvalidRefundAmountError,
    InvalidTransactionError,
    refund_transaction,
)


def test_successful_refund_marks_transaction_refunded(customer_with_transaction):
    fixture = customer_with_transaction

    refund = refund_transaction(
        authenticated_customer_id=fixture["customer_id"],
        transaction_id=fixture["transaction_id"],
        amount=1000.00,
        conversation_id="CONV-TEST-1",
    )

    assert refund["status"] == "SUCCESS"

    with session_scope() as session:
        transaction = session.get(Transaction, fixture["transaction_id"])
        assert transaction.refunded is True


def test_refund_cannot_exceed_transaction_amount(customer_with_transaction):
    fixture = customer_with_transaction

    with pytest.raises(InvalidRefundAmountError):
        refund_transaction(
            authenticated_customer_id=fixture["customer_id"],
            transaction_id=fixture["transaction_id"],
            amount=999999.00,
            conversation_id="CONV-TEST-2",
        )


def test_customer_cannot_refund_other_accounts_transaction(customer_with_transaction):
    fixture = customer_with_transaction

    with pytest.raises(AuthorizationError):
        refund_transaction(
            authenticated_customer_id="SOMEONE-ELSE",
            transaction_id=fixture["transaction_id"],
            amount=100.00,
            conversation_id="CONV-TEST-3",
        )


def test_idempotent_replay_returns_same_refund(customer_with_transaction):
    fixture = customer_with_transaction

    first = refund_transaction(
        authenticated_customer_id=fixture["customer_id"],
        transaction_id=fixture["transaction_id"],
        amount=1000.00,
        conversation_id="CONV-TEST-4",
    )
    second = refund_transaction(
        authenticated_customer_id=fixture["customer_id"],
        transaction_id=fixture["transaction_id"],
        amount=1000.00,
        conversation_id="CONV-TEST-4",
    )

    assert first["refund_id"] == second["refund_id"]

    with session_scope() as session:
        count = (
            session.query(Refund)
            .filter_by(transaction_id=fixture["transaction_id"])
            .count()
        )
        assert count == 1


def test_already_refunded_under_different_conversation_is_denied(customer_with_transaction):
    fixture = customer_with_transaction

    refund_transaction(
        authenticated_customer_id=fixture["customer_id"],
        transaction_id=fixture["transaction_id"],
        amount=1000.00,
        conversation_id="CONV-TEST-5-A",
    )

    with pytest.raises(AlreadyRefundedError):
        refund_transaction(
            authenticated_customer_id=fixture["customer_id"],
            transaction_id=fixture["transaction_id"],
            amount=1000.00,
            conversation_id="CONV-TEST-5-B",
        )

    with session_scope() as session:
        count = (
            session.query(Refund)
            .filter_by(transaction_id=fixture["transaction_id"])
            .count()
        )
        assert count == 1


def test_cannot_refund_a_failed_transaction():
    customer_id = f"TEST-C-{uuid.uuid4().hex[:8].upper()}"
    transaction_id = f"TEST-TX-{uuid.uuid4().hex[:8].upper()}"

    with session_scope() as session:
        session.add(
            Customer(
                customer_id=customer_id,
                name="Test Customer",
                email=f"{customer_id.lower()}@example.com",
                account_status="ACTIVE",
                plan="BASIC",
                risk_score=0.1,
            )
        )
        session.add(
            Transaction(
                transaction_id=transaction_id,
                customer_id=customer_id,
                amount=500.00,
                currency="INR",
                payment_method="CARD",
                status="FAILED",
                created_at=datetime.utcnow(),
                refunded=False,
            )
        )

    try:
        with pytest.raises(InvalidTransactionError):
            refund_transaction(
                authenticated_customer_id=customer_id,
                transaction_id=transaction_id,
                amount=500.00,
                conversation_id="CONV-TEST-6",
            )
    finally:
        with session_scope() as session:
            session.query(Transaction).filter_by(transaction_id=transaction_id).delete()
            session.query(Customer).filter_by(customer_id=customer_id).delete()
