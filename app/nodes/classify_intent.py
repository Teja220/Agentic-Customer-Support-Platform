"""Intent classification node (blueprint section 9) — an LLM node, not a
tool/agent node: it makes exactly one structured-output call and returns.
"""

from langchain_core.messages import SystemMessage

from app.graph.schemas import IntentClassification
from app.graph.state import SupportState
from app.llm import get_chat_model
from app.prompts.router import ROUTER_PROMPT
from app.services import audit


def classify_intent_node(state: SupportState) -> dict:
    message = state["messages"][-1]

    classifier = get_chat_model().with_structured_output(IntentClassification)

    result: IntentClassification = classifier.invoke(
        [SystemMessage(content=ROUTER_PROMPT), message]
    )

    audit.record_event(
        conversation_id=state.get("conversation_id", ""),
        customer_id=state.get("authenticated_customer_id"),
        event_type=audit.INTENT_CLASSIFIED,
        details={
            "category": result.category,
            "subcategory": result.subcategory,
            "confidence": result.confidence,
        },
    )

    return {
        "category": result.category,
        "subcategory": result.subcategory,
        "intent_confidence": result.confidence,
    }
