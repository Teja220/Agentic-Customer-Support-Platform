"""Structured-output schema validation (blueprint section 7).

These are the contracts every LLM decision point is bound to via
`.with_structured_output(...)` — if the model (or a future prompt change)
produces something outside these constraints, Pydantic should reject it
before it ever reaches application logic.
"""

import pytest
from pydantic import ValidationError

from app.graph.schemas import IntentClassification, ProposedAction, RiskDecision


def test_valid_intent_classification():
    result = IntentClassification(category="billing", subcategory="duplicate_payment", confidence=0.97)
    assert result.category == "billing"


def test_intent_classification_rejects_unknown_category():
    with pytest.raises(ValidationError):
        IntentClassification(category="not_a_real_category", subcategory="refund", confidence=0.9)


def test_intent_classification_rejects_out_of_range_confidence():
    with pytest.raises(ValidationError):
        IntentClassification(category="billing", subcategory="refund", confidence=1.5)


def test_intent_classification_rejects_mismatched_subcategory_literal():
    with pytest.raises(ValidationError):
        IntentClassification(category="billing", subcategory="not_a_real_subcategory", confidence=0.9)


def test_proposed_action_supports_refund_and_cancel_order():
    refund = ProposedAction(action="refund", transaction_id="TX1", amount=100, reason="dup", confidence=0.9)
    cancel = ProposedAction(action="cancel_order", order_id="ORD1", reason="eligible", confidence=0.9)
    assert refund.action == "refund"
    assert cancel.action == "cancel_order"


def test_proposed_action_rejects_unknown_action():
    with pytest.raises(ValidationError):
        ProposedAction(action="delete_account", reason="nope", confidence=0.9)


def test_risk_decision_requires_valid_level():
    with pytest.raises(ValidationError):
        RiskDecision(level="extreme", requires_approval=True, reason="bad")

    risk = RiskDecision(level="medium", requires_approval=True, reason="ok")
    assert risk.level == "medium"
