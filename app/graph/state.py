"""Central graph state (blueprint section 6).

Deliberately holds facts, not chains of reasoning: every field here is
something a downstream node, an evaluator, or a human reviewer can inspect
without re-deriving it from a wall of LLM text.
"""

from typing import Annotated, Literal

from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class SupportState(TypedDict, total=False):
    messages: Annotated[list, add_messages]

    conversation_id: str

    # --- Identity ---
    # customer_id may be parsed from the message; authenticated_customer_id
    # comes only from the request header and always wins (blueprint section 30).
    customer_id: str
    authenticated_customer_id: str
    customer: dict

    # --- Classification ---
    category: Literal["billing", "order", "technical", "fraud", "general"]
    subcategory: str
    intent_confidence: float

    # --- Enterprise data gathered by tool/agent nodes ---
    transactions: list[dict]
    duplicate_check: dict
    order: dict
    cancellation_eligibility: dict
    subscription: dict
    technical_error_code: str | None

    # --- RAG ---
    retrieved_documents: list[dict]

    # --- Decision ---
    proposed_action: dict
    decision_reason: str
    decision_confidence: float

    # --- Risk ---
    risk_level: Literal["low", "medium", "high"]
    requires_approval: bool
    risk_reason: str

    # --- HITL ---
    approval_status: Literal["not_required", "pending", "approved", "rejected"]
    approval_reviewer: str

    # --- Execution ---
    execution_result: dict
    verification_result: dict

    # --- Resolution ---
    resolution_status: Literal[
        "resolved", "awaiting_approval", "escalated", "rejected", "needs_clarification"
    ]
    ticket: dict

    # --- Safety ---
    safety_flags: list[str]
    blocked: bool

    # --- Audit ---
    audit_log: list[dict]
