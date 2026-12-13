"""Conversation status + audit-history endpoint (blueprint section 29),
plus a queue listing so the Agent Console can show everything pending
without a reviewer already knowing a conversation id.
"""

from fastapi import APIRouter

from app.graph.runner import get_conversation_snapshot, list_pending_conversations
from app.services.audit import get_audit_trail

router = APIRouter(prefix="/api", tags=["conversations"])


@router.get("/conversations")
def list_conversations(status: str | None = None) -> list[dict]:
    """List conversations for the Agent Console queue.

    ?status=awaiting_approval  -> conversations with an action pending review
    ?status=escalated          -> conversations that opened a ticket
    (omit status entirely to list everything, most-recently-updated first)
    """

    return list_pending_conversations(status=status)


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str) -> dict:
    snapshot = get_conversation_snapshot(conversation_id)
    snapshot["audit_trail"] = get_audit_trail(conversation_id)
    return snapshot
