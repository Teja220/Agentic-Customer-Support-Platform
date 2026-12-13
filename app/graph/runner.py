"""Thin orchestration layer between the FastAPI routes and the compiled
LangGraph (blueprint sections 27-29).

Not called out as its own file in the blueprint's repo tree, but factored
out so app/api/chat.py, approval.py and conversations.py don't each
reimplement "how do I read a LangGraph interrupt" and "how do I shape the
API response."
"""

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.graph.builder import get_graph
from app.services import conversation_registry


def _config(conversation_id: str) -> dict:
    return {"configurable": {"thread_id": conversation_id}}


def _shape_response(conversation_id: str, result: dict) -> dict:
    if "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        return {
            "status": "awaiting_approval",
            "conversation_id": conversation_id,
            "pending_action": payload,
        }

    messages = result.get("messages", [])
    reply = messages[-1].content if messages else ""

    status_map = {
        "resolved": "resolved",
        "rejected": "rejected",
        "escalated": "escalated",
        "needs_clarification": "needs_clarification",
    }
    status = status_map.get(result.get("resolution_status"), "resolved")

    response = {
        "status": status,
        "conversation_id": conversation_id,
        "message": reply,
    }

    if result.get("ticket"):
        response["ticket"] = result["ticket"]

    if result.get("execution_result"):
        response["execution_result"] = result["execution_result"]

    return response


def _update_registry(conversation_id: str, result: dict) -> None:
    """Keep the Agent Console's pending-queue index in sync with whatever
    the graph just did. Called after every invoke/resume so the console
    never has to already know a conversation id to find it (see
    app/services/conversation_registry.py).
    """

    status = "awaiting_approval" if "__interrupt__" in result else (result.get("resolution_status") or "in_progress")

    messages = result.get("messages", [])
    last_message = messages[-1].content if messages else None

    conversation_registry.upsert_conversation(
        conversation_id=conversation_id,
        customer_id=result.get("customer_id"),
        category=result.get("category"),
        subcategory=result.get("subcategory"),
        status=status,
        risk_level=result.get("risk_level"),
        proposed_action=result.get("proposed_action"),
        ticket=result.get("ticket"),
        last_message=last_message,
    )


def start_or_continue_conversation(
    conversation_id: str, authenticated_customer_id: str, message: str
) -> dict:
    graph = get_graph()
    config = _config(conversation_id)

    current = graph.get_state(config)

    if current.next:
        # A previous turn is paused on a human-approval interrupt; a new
        # chat message can't be injected mid-approval. Surface the pending
        # decision again instead of silently dropping the message.
        interrupts = current.tasks[0].interrupts if current.tasks else []
        registry_source = dict(current.values)
        registry_source["__interrupt__"] = interrupts
        _update_registry(conversation_id, registry_source)
        return _shape_response(conversation_id, {"__interrupt__": interrupts})

    input_state = {
        "conversation_id": conversation_id,
        "authenticated_customer_id": authenticated_customer_id,
        "customer_id": authenticated_customer_id,
        "messages": [HumanMessage(content=message)],
    }

    result = graph.invoke(input_state, config)
    _update_registry(conversation_id, result)
    return _shape_response(conversation_id, result)


def resume_conversation(conversation_id: str, decision: str, reviewer: str) -> dict:
    graph = get_graph()
    config = _config(conversation_id)

    result = graph.invoke(Command(resume={"decision": decision, "reviewer": reviewer}), config)
    _update_registry(conversation_id, result)
    return _shape_response(conversation_id, result)


def get_conversation_snapshot(conversation_id: str) -> dict:
    graph = get_graph()
    config = _config(conversation_id)
    state = graph.get_state(config)

    pending_action = None
    if state.tasks and state.tasks[0].interrupts:
        pending_action = state.tasks[0].interrupts[0].value

    return {
        "conversation_id": conversation_id,
        "customer_id": state.values.get("customer_id"),
        "status": state.values.get("resolution_status"),
        "pending_action": pending_action,
        "category": state.values.get("category"),
        "subcategory": state.values.get("subcategory"),
        "intent_confidence": state.values.get("intent_confidence"),
        "risk_level": state.values.get("risk_level"),
        "requires_approval": state.values.get("requires_approval"),
        "proposed_action": state.values.get("proposed_action"),
        "execution_result": state.values.get("execution_result"),
        "ticket": state.values.get("ticket"),
    }


def list_pending_conversations(status: str | None = None) -> list[dict]:
    return conversation_registry.list_conversations(status=status)
