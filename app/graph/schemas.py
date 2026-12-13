"""Structured-output schemas used at every LLM decision point.

We never ask the model for free-form JSON and hand-parse it (blueprint
section 7) — every LLM call that needs to make a decision binds one of
these via `.with_structured_output(...)`.
"""

from typing import Literal

from pydantic import BaseModel, Field


class IntentClassification(BaseModel):
    """Output of the router / classify_intent node (blueprint section 7)."""

    category: Literal["billing", "order", "technical", "fraud", "general"]

    subcategory: Literal[
        "duplicate_payment",
        "refund",
        "failed_payment",
        "subscription",
        "order_status",
        "cancel_order",
        "delivery_problem",
        "login",
        "application_error",
        "unknown_transaction",
        "general",
    ]

    confidence: float = Field(ge=0, le=1)


class ProposedAction(BaseModel):
    """Output of the decision node (blueprint section 19).

    The LLM proposes; it never executes. Everything downstream (risk
    engine, approval, execute) treats this as an untrusted recommendation.
    """

    # "cancel_order" extends the blueprint's original action set so this one
    # schema can serve both the billing (refund) and order-cancellation
    # decision nodes instead of duplicating near-identical schemas.
    action: Literal[
        "refund", "cancel_order", "reject", "escalate", "request_information", "no_action"
    ]

    transaction_id: str | None = None
    order_id: str | None = None

    amount: float | None = None

    reason: str

    confidence: float = Field(ge=0, le=1)


class RiskDecision(BaseModel):
    """Output of the deterministic risk engine (blueprint section 20).

    Note this is NOT an LLM structured-output target — it's constructed
    directly by app/services/risk_engine.py from plain Python rules. It's
    defined here because it's part of the same decision-schema family and
    is stored verbatim into SupportState.
    """

    level: Literal["low", "medium", "high"]
    requires_approval: bool
    reason: str


class ClarificationRequest(BaseModel):
    """Used when intent confidence is below threshold (blueprint section 10)."""

    question: str
