"""Shared policy-retrieval node (blueprint section 17), used by the
billing, order-cancellation and technical-support workflows.

Builds a retrieval query from what's already known in state rather than
handing the raw customer message to the vector search unmodified — a
confirmed duplicate should search for duplicate-payment policy specifically,
not just whatever words the customer happened to use.
"""

from app.graph.state import SupportState
from app.rag.retriever import retrieve_policy
from app.services import audit

_SUBCATEGORY_QUERIES = {
    "duplicate_payment": "duplicate payment refund authorization policy",
    "refund": "refund eligibility and approval policy",
    "failed_payment": "failed payment policy",
    "subscription": "subscription cancellation and billing policy",
    "cancel_order": "order cancellation eligibility policy",
    "delivery_problem": "shipping delay and delivery policy",
}


def _build_query(state: SupportState) -> str:
    subcategory = state.get("subcategory", "")
    if subcategory in _SUBCATEGORY_QUERIES:
        return _SUBCATEGORY_QUERIES[subcategory]

    if state.get("category") == "technical":
        error_code = state.get("technical_error_code")
        if error_code:
            return f"{error_code} troubleshooting steps"

    messages = state.get("messages", [])
    return getattr(messages[-1], "content", "") if messages else "general support policy"


def retrieve_policy_node(state: SupportState) -> dict:
    query = _build_query(state)
    documents = retrieve_policy(query, k=4)

    if documents:
        top = documents[0]
        audit.record_event(
            conversation_id=state.get("conversation_id", ""),
            customer_id=state.get("authenticated_customer_id"),
            event_type=audit.POLICY_RETRIEVED,
            details={
                "query": query,
                "document": top["document"],
                "section": top["section"],
                "version": top["version"],
            },
        )

    return {"retrieved_documents": documents}
