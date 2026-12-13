"""Decision node (blueprint section 19) — the LLM proposes, it never executes.

Assembles the facts already gathered by the billing/orders node plus
retrieved policy into a compact context, then asks for a structured
ProposedAction. Everything downstream (risk engine, approval, execute)
treats this as an untrusted recommendation, not a command.
"""

import json

from langchain_core.messages import HumanMessage, SystemMessage

from app.graph.schemas import ProposedAction
from app.graph.state import SupportState
from app.llm import get_chat_model
from app.prompts.billing import DECISION_SYSTEM_PROMPT
from app.services import audit


def _build_facts(state: SupportState) -> dict:
    facts: dict = {
        "customer_id": state.get("customer_id"),
        "category": state.get("category"),
        "subcategory": state.get("subcategory"),
        "retrieved_policy": [
            {
                "document": doc["document"],
                "section": doc["section"],
                "version": doc["version"],
                "content": doc["content"],
            }
            for doc in state.get("retrieved_documents", [])
        ],
    }

    if state.get("category") == "billing":
        facts["transactions"] = state.get("transactions", [])
        facts["duplicate_check"] = state.get("duplicate_check", {})
        facts["subscription"] = state.get("subscription", {})
    elif state.get("category") == "order":
        facts["order"] = state.get("order", {})
        facts["cancellation_eligibility"] = state.get("cancellation_eligibility", {})

    return facts


def decision_node(state: SupportState) -> dict:
    customer_message = state["messages"][-1]
    facts = _build_facts(state)

    decision_llm = get_chat_model().with_structured_output(ProposedAction)

    result: ProposedAction = decision_llm.invoke(
        [
            SystemMessage(content=DECISION_SYSTEM_PROMPT),
            customer_message,
            HumanMessage(content=f"Verified facts:\n{json.dumps(facts, default=str, indent=2)}"),
        ]
    )

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.ACTION_PROPOSED,
        action=result.action,
        details={
            "transaction_id": result.transaction_id,
            "order_id": result.order_id,
            "amount": result.amount,
            "confidence": result.confidence,
        },
    )

    return {
        "proposed_action": result.model_dump(),
        "decision_reason": result.reason,
        "decision_confidence": result.confidence,
    }
