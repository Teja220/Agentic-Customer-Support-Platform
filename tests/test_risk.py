"""Risk-engine tier tests (blueprint section 20). Pure functions, no I/O."""

from app.graph.schemas import ProposedAction
from app.services.risk_engine import evaluate_order_cancellation_risk, evaluate_refund_risk


def _refund_action(amount):
    return ProposedAction(action="refund", transaction_id="TX1", amount=amount, reason="test", confidence=0.9)


def test_low_amount_is_auto_approved():
    risk = evaluate_refund_risk(_refund_action(500), category="billing")
    assert risk.level == "low"
    assert risk.requires_approval is False


def test_medium_amount_requires_approval():
    risk = evaluate_refund_risk(_refund_action(2999), category="billing")
    assert risk.level == "medium"
    assert risk.requires_approval is True


def test_high_amount_escalates():
    risk = evaluate_refund_risk(_refund_action(9999), category="billing")
    assert risk.level == "high"
    assert risk.requires_approval is True


def test_boundary_at_auto_approve_limit_requires_approval():
    # Strictly greater-than 1000 triggers approval; exactly 1000 does not.
    assert evaluate_refund_risk(_refund_action(1000), category="billing").level == "low"
    assert evaluate_refund_risk(_refund_action(1000.01), category="billing").level == "medium"


def test_fraud_category_always_high_regardless_of_amount():
    risk = evaluate_refund_risk(_refund_action(50), category="fraud")
    assert risk.level == "high"
    assert risk.requires_approval is True


def test_order_cancellation_is_low_risk_by_default():
    action = ProposedAction(action="cancel_order", order_id="ORD1", reason="test", confidence=0.9)
    risk = evaluate_order_cancellation_risk(action, category="order")
    assert risk.level == "low"
    assert risk.requires_approval is False


def test_order_cancellation_under_fraud_category_is_high():
    action = ProposedAction(action="cancel_order", order_id="ORD1", reason="test", confidence=0.9)
    risk = evaluate_order_cancellation_risk(action, category="fraud")
    assert risk.level == "high"
    assert risk.requires_approval is True
