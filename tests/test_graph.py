"""Graph structure + routing tests (blueprint sections 10, 25, 26, 36).

Uses the uncompiled-graph builder directly and compiles without a
checkpointer, so this test needs neither Postgres nor a Gemini API key —
it verifies the graph is wired correctly, not that the LLM nodes behave
(that's the evaluation harness's job against a live stack).
"""

from app.graph.builder import _build_uncompiled_graph
from app.graph.routes import (
    route_after_approval,
    route_after_orders,
    route_after_retrieve_policy,
    route_after_verify,
    route_category,
    route_risk,
)


def test_graph_compiles_without_a_checkpointer():
    graph = _build_uncompiled_graph().compile()
    node_names = set(graph.get_graph().nodes.keys())

    expected_nodes = {
        "guardrails",
        "identify_customer",
        "classify",
        "billing",
        "orders",
        "technical",
        "retrieve_policy",
        "decision",
        "risk",
        "approval",
        "execute",
        "verify",
        "escalate",
        "response",
    }
    assert expected_nodes.issubset(node_names)


def test_fraud_routes_directly_to_escalation_bypassing_decision_pipeline():
    assert route_category({"category": "fraud", "intent_confidence": 0.99}) == "fraud_escalation"


def test_low_confidence_routes_to_clarification():
    assert route_category({"category": "billing", "intent_confidence": 0.4}) == "clarification"


def test_billing_and_order_route_to_their_domain_node():
    assert route_category({"category": "billing", "intent_confidence": 0.9}) == "billing"
    assert route_category({"category": "order", "intent_confidence": 0.9}) == "orders"
    assert route_category({"category": "technical", "intent_confidence": 0.9}) == "technical"


def test_order_status_terminates_without_risk_pipeline():
    assert route_after_orders({"subcategory": "order_status"}) == "response"


def test_cancel_order_enters_policy_and_risk_pipeline():
    assert route_after_orders({"subcategory": "cancel_order"}) == "retrieve_policy"


def test_technical_stops_after_retrieval():
    assert route_after_retrieve_policy({"category": "technical"}) == "response"


def test_billing_continues_to_decision_after_retrieval():
    assert route_after_retrieve_policy({"category": "billing"}) == "decision"


def test_risk_routing_matches_blueprint_tiers():
    assert route_risk({"risk_level": "low"}) == "execute"
    assert route_risk({"risk_level": "medium"}) == "approval"
    assert route_risk({"risk_level": "high"}) == "escalate"


def test_approval_routing():
    assert route_after_approval({"approval_status": "approved"}) == "execute"
    assert route_after_approval({"approval_status": "rejected"}) == "response"


def test_verification_routing():
    assert route_after_verify({"verification_result": {"verified": True}}) == "response"
    assert route_after_verify({"verification_result": {"verified": False}}) == "escalate"
