"""Graph assembly (blueprint section 25).

Wires the LLM nodes (classify, decision, response), tool/agent nodes
(billing, orders, technical) and deterministic nodes (guardrails, risk,
execute, verify, escalation, approval) into one LangGraph, per the
section 48 principle: not every step needs to be an "agent".

A Postgres checkpointer backs the graph so approval_node's interrupt()
can pause a conversation across separate API requests (blueprint section
21) — the graph resumes exactly where it left off once a reviewer submits
a decision.
"""

from functools import lru_cache

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg_pool import ConnectionPool

from app.config import get_settings
from app.graph.routes import (
    route_after_approval,
    route_after_guardrails,
    route_after_orders,
    route_after_retrieve_policy,
    route_after_verify,
    route_category,
    route_risk,
)
from app.graph.state import SupportState
from app.nodes.approval import approval_node
from app.nodes.billing import billing_node
from app.nodes.classify_intent import classify_intent_node
from app.nodes.decision import decision_node
from app.nodes.escalation import escalation_node
from app.nodes.execute import execute_node
from app.nodes.guardrails import guardrails_node
from app.nodes.identify_customer import identify_customer_node
from app.nodes.orders import orders_node
from app.nodes.response import response_node
from app.nodes.retrieve_policy import retrieve_policy_node
from app.nodes.risk import risk_node
from app.nodes.technical import technical_node
from app.nodes.verify import verify_node


def _psycopg_conn_string(database_url: str) -> str:
    """PostgresSaver wants a plain libpq connection string; SQLAlchemy's
    engine uses the postgresql+psycopg:// dialect prefix.
    """

    return database_url.replace("postgresql+psycopg://", "postgresql://")


def _build_uncompiled_graph() -> StateGraph:
    graph = StateGraph(SupportState)

    graph.add_node("guardrails", guardrails_node)
    graph.add_node("identify_customer", identify_customer_node)
    graph.add_node("classify", classify_intent_node)
    graph.add_node("billing", billing_node)
    graph.add_node("orders", orders_node)
    graph.add_node("technical", technical_node)
    graph.add_node("retrieve_policy", retrieve_policy_node)
    graph.add_node("decision", decision_node)
    graph.add_node("risk", risk_node)
    graph.add_node("approval", approval_node)
    graph.add_node("execute", execute_node)
    graph.add_node("verify", verify_node)
    graph.add_node("escalate", escalation_node)
    graph.add_node("response", response_node)

    graph.add_edge(START, "guardrails")

    graph.add_conditional_edges(
        "guardrails",
        route_after_guardrails,
        {"blocked": "response", "continue": "identify_customer"},
    )
    graph.add_conditional_edges(
        "identify_customer",
        route_after_guardrails,  # same "blocked"/"continue" shape
        {"blocked": "response", "continue": "classify"},
    )

    graph.add_conditional_edges(
        "classify",
        route_category,
        {
            "billing": "billing",
            "orders": "orders",
            "technical": "technical",
            "fraud_escalation": "escalate",
            "clarification": "response",
            "general": "response",
        },
    )

    graph.add_edge("billing", "retrieve_policy")
    graph.add_edge("technical", "retrieve_policy")

    graph.add_conditional_edges(
        "orders",
        route_after_orders,
        {"retrieve_policy": "retrieve_policy", "response": "response"},
    )

    graph.add_conditional_edges(
        "retrieve_policy",
        route_after_retrieve_policy,
        {"response": "response", "decision": "decision"},
    )

    graph.add_edge("decision", "risk")

    graph.add_conditional_edges(
        "risk",
        route_risk,
        {"execute": "execute", "approval": "approval", "escalate": "escalate"},
    )

    graph.add_conditional_edges(
        "approval",
        route_after_approval,
        {"execute": "execute", "response": "response"},
    )

    graph.add_edge("execute", "verify")

    graph.add_conditional_edges(
        "verify",
        route_after_verify,
        {"response": "response", "escalate": "escalate"},
    )

    graph.add_edge("escalate", "response")
    graph.add_edge("response", END)

    return graph


@lru_cache
def get_graph():
    """Compile once per process and reuse — building the graph and opening
    the checkpointer connection pool on every request would be wasteful.
    """

    settings = get_settings()
    conn_string = _psycopg_conn_string(settings.database_url)

    # autocommit + prepare_threshold=0 mirror langgraph-checkpoint-postgres's
    # documented setup — required for the saver's internal transaction
    # handling and to avoid prepared-statement issues behind poolers.
    pool = ConnectionPool(
        conninfo=conn_string,
        max_size=10,
        kwargs={"autocommit": True, "prepare_threshold": 0},
    )

    checkpointer = PostgresSaver(pool)
    checkpointer.setup()

    return _build_uncompiled_graph().compile(checkpointer=checkpointer)
