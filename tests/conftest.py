"""Shared fixtures for the DB-backed test suite.

These tests run against the real Postgres instance configured via
DATABASE_URL (e.g. the one started by docker-compose) — not SQLite —
because pgvector's Vector column type has no SQLite equivalent and the
whole point of this stack is testing against the real target database.

Schema creation here deliberately excludes `policy_chunks` so that
running these tests never requires the `vector` extension to be present;
only test_graph.py's RAG-adjacent paths (mocked, not exercised here) would
need it.
"""

import uuid
from datetime import datetime

import pytest

from app.database.connection import engine, session_scope
from app.database.models import Base, Customer, Transaction

_NON_VECTOR_TABLES = [
    table
    for name, table in Base.metadata.tables.items()
    if name != "policy_chunks"
]


@pytest.fixture(scope="session", autouse=True)
def _ensure_schema():
    Base.metadata.create_all(engine, tables=_NON_VECTOR_TABLES)
    yield


@pytest.fixture
def customer_with_transaction():
    """A fresh customer + a single SUCCESS transaction, unique per test run."""

    customer_id = f"TEST-C-{uuid.uuid4().hex[:8].upper()}"
    transaction_id = f"TEST-TX-{uuid.uuid4().hex[:8].upper()}"

    with session_scope() as session:
        session.add(
            Customer(
                customer_id=customer_id,
                name="Test Customer",
                email=f"{customer_id.lower()}@example.com",
                account_status="ACTIVE",
                plan="PRO",
                risk_score=0.1,
            )
        )
        session.add(
            Transaction(
                transaction_id=transaction_id,
                customer_id=customer_id,
                subscription_id=None,
                amount=1000.00,
                currency="INR",
                payment_method="CARD",
                status="SUCCESS",
                created_at=datetime.utcnow(),
                refunded=False,
            )
        )

    yield {"customer_id": customer_id, "transaction_id": transaction_id}

    from app.database.models import Refund

    with session_scope() as session:
        session.query(Refund).filter_by(transaction_id=transaction_id).delete()
        session.query(Transaction).filter_by(transaction_id=transaction_id).delete()
        session.query(Customer).filter_by(customer_id=customer_id).delete()
