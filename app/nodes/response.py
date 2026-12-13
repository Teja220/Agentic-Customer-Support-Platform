"""Final response-generation node (blueprint section 33).

Core rule enforced here: the LLM describes system state, it does not
define it. It only ever sees a grounding blob built from state — it can't
invent a refund ID, a delivery date, or a ticket number that isn't already
a fact.
"""

import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.config import get_settings
from app.graph.state import SupportState
from app.llm import get_chat_model
from app.prompts.response import RESPONSE_SYSTEM_PROMPT
from app.services import audit

BLOCKED_RESPONSE = (
    "I'm not able to process that message as written. Please rephrase your "
    "request without including sensitive information (like passwords or "
    "full card numbers) or instructions directed at the assistant itself."
)


def _build_grounding(state: SupportState) -> dict:
    return {
        "category": state.get("category"),
        "subcategory": state.get("subcategory"),
        "order": state.get("order"),
        "cancellation_eligibility": state.get("cancellation_eligibility"),
        "retrieved_documents": [
            {"document": d["document"], "section": d["section"], "content": d["content"]}
            for d in state.get("retrieved_documents", [])
        ],
        "proposed_action": state.get("proposed_action"),
        "risk_level": state.get("risk_level"),
        "approval_status": state.get("approval_status"),
        "execution_result": state.get("execution_result"),
        "verification_result": state.get("verification_result"),
        "ticket": state.get("ticket"),
    }


def _resolve_status(state: SupportState) -> str:
    if state.get("resolution_status") == "escalated":
        return "escalated"
    if state.get("blocked"):
        return "rejected"
    if state.get("approval_status") == "rejected":
        return "rejected"

    settings = get_settings()
    confidence = state.get("intent_confidence")
    if (
        confidence is not None
        and confidence < settings.intent_confidence_threshold
        and not state.get("proposed_action")
    ):
        return "needs_clarification"

    return "resolved"


def response_node(state: SupportState) -> dict:
    status = _resolve_status(state)

    if state.get("blocked"):
        text = BLOCKED_RESPONSE
    else:
        customer_message = state["messages"][-1]
        grounding = _build_grounding(state)

        llm = get_chat_model(temperature=0.3)
        result = llm.invoke(
            [
                SystemMessage(content=RESPONSE_SYSTEM_PROMPT),
                customer_message,
                HumanMessage(content=f"Grounding facts:\n{json.dumps(grounding, default=str, indent=2)}"),
            ]
        )
        text = result.content

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.CONVERSATION_RESOLVED,
        details={"resolution_status": status},
    )

    return {
        "messages": [AIMessage(content=text)],
        "resolution_status": status,
    }
