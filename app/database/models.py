"""SQLAlchemy models — the ground truth for customer/financial data.

The agent never writes raw SQL (blueprint section 11). Every read or write
goes through a repository/service function defined on top of these models,
so the LLM only ever sees the narrow surface exposed by app/tools.
"""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# gemini-embedding-001's native output size is 3072-dimensional vectors.
EMBEDDING_DIM = 3072


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    account_status: Mapped[str] = mapped_column(String(20), nullable=False)
    plan: Mapped[str | None] = mapped_column(String(30))

    risk_score: Mapped[float] = mapped_column(Numeric(5, 4), default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="customer")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="customer")
    orders: Mapped[list["Order"]] = relationship(back_populates="customer")


class Subscription(Base):
    __tablename__ = "subscriptions"

    subscription_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id"))

    plan: Mapped[str | None] = mapped_column(String(30))
    amount: Mapped[float | None] = mapped_column(Numeric(10, 2))
    currency: Mapped[str | None] = mapped_column(String(10))

    status: Mapped[str | None] = mapped_column(String(20))

    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    next_billing_date: Mapped[datetime | None] = mapped_column(DateTime)

    customer: Mapped["Customer"] = relationship(back_populates="subscriptions")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="subscription")


class Transaction(Base):
    __tablename__ = "transactions"

    transaction_id: Mapped[str] = mapped_column(String(30), primary_key=True)

    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id"))
    subscription_id: Mapped[str | None] = mapped_column(
        ForeignKey("subscriptions.subscription_id")
    )

    amount: Mapped[float] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(10))

    payment_method: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20))

    created_at: Mapped[datetime] = mapped_column(DateTime)

    refunded: Mapped[bool] = mapped_column(Boolean, default=False)

    customer: Mapped["Customer"] = relationship(back_populates="transactions")
    subscription: Mapped["Subscription | None"] = relationship(back_populates="transactions")
    refunds: Mapped[list["Refund"]] = relationship(back_populates="transaction")


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(30), primary_key=True)

    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id"))

    product_name: Mapped[str | None] = mapped_column(String(200))

    amount: Mapped[float | None] = mapped_column(Numeric(10, 2))

    order_status: Mapped[str | None] = mapped_column(String(30))
    shipping_status: Mapped[str | None] = mapped_column(String(30))

    created_at: Mapped[datetime] = mapped_column(DateTime)
    expected_delivery: Mapped[datetime | None] = mapped_column(DateTime)

    customer: Mapped["Customer"] = relationship(back_populates="orders")


class Refund(Base):
    __tablename__ = "refunds"

    refund_id: Mapped[str] = mapped_column(String(30), primary_key=True)

    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.transaction_id"))
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id"))

    amount: Mapped[float] = mapped_column(Numeric(10, 2))

    reason: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str] = mapped_column(String(30))

    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True)

    approved_by: Mapped[str | None] = mapped_column(String(100))

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    transaction: Mapped["Transaction"] = relationship(back_populates="refunds")


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    ticket_id: Mapped[str] = mapped_column(String(30), primary_key=True)

    customer_id: Mapped[str | None] = mapped_column(String(20))

    category: Mapped[str | None] = mapped_column(String(50))

    priority: Mapped[str | None] = mapped_column(String(20))

    description: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str | None] = mapped_column(String(30))

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    conversation_id: Mapped[str | None] = mapped_column(String(100))

    customer_id: Mapped[str | None] = mapped_column(String(20))

    event_type: Mapped[str] = mapped_column(String(50))

    action: Mapped[str | None] = mapped_column(String(100))

    details: Mapped[dict | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PolicyChunk(Base):
    """RAG store for knowledge_base/*.md, embedded via pgvector.

    Not in the original blueprint section 4 DDL list, but required to back
    app/rag/retriever.py (section 17) with a real vector similarity search.
    """

    __tablename__ = "policy_chunks"
    __table_args__ = (UniqueConstraint("document", "section", "version", name="uq_policy_chunk"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    document: Mapped[str] = mapped_column(String(100))
    section: Mapped[str] = mapped_column(String(100))
    version: Mapped[str] = mapped_column(String(20))
    effective_date: Mapped[str | None] = mapped_column(String(20))

    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM))

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ConversationRecord(Base):
    """A lightweight, queryable index over LangGraph threads.

    Not in the original blueprint's DDL list. The graph's own state lives in
    the LangGraph checkpointer tables, which are keyed by thread_id and not
    practical to list/filter by status directly. This table is upserted
    every time a conversation's status changes (see
    app/services/conversation_registry.py) so the Agent Console can show
    "everything awaiting approval right now" without needing to already
    know a conversation id.
    """

    __tablename__ = "conversations"

    conversation_id: Mapped[str] = mapped_column(String(100), primary_key=True)

    customer_id: Mapped[str | None] = mapped_column(String(20))

    category: Mapped[str | None] = mapped_column(String(20))
    subcategory: Mapped[str | None] = mapped_column(String(50))

    status: Mapped[str] = mapped_column(String(30))
    risk_level: Mapped[str | None] = mapped_column(String(10))

    proposed_action: Mapped[dict | None] = mapped_column(JSONB)
    ticket: Mapped[dict | None] = mapped_column(JSONB)

    last_message: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
