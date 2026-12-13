"""Queryable conversation index backing the Agent Console's pending queue.

See app/database/models.py::ConversationRecord for why this exists
alongside the LangGraph checkpointer.
"""

from datetime import datetime

from app.database.connection import session_scope
from app.database.models import ConversationRecord


def _serialize(record: ConversationRecord) -> dict:
    return {
        "conversation_id": record.conversation_id,
        "customer_id": record.customer_id,
        "category": record.category,
        "subcategory": record.subcategory,
        "status": record.status,
        "risk_level": record.risk_level,
        "proposed_action": record.proposed_action,
        "ticket": record.ticket,
        "last_message": record.last_message,
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
    }


def upsert_conversation(
    conversation_id: str,
    customer_id: str | None,
    category: str | None,
    subcategory: str | None,
    status: str | None,
    risk_level: str | None,
    proposed_action: dict | None,
    ticket: dict | None,
    last_message: str | None,
) -> None:
    with session_scope() as session:
        record = session.get(ConversationRecord, conversation_id)

        if record is None:
            record = ConversationRecord(conversation_id=conversation_id)
            session.add(record)

        record.customer_id = customer_id
        record.category = category
        record.subcategory = subcategory
        record.status = status or "in_progress"
        record.risk_level = risk_level
        record.proposed_action = proposed_action
        record.ticket = ticket
        record.last_message = last_message
        record.updated_at = datetime.utcnow()


def list_conversations(status: str | None = None) -> list[dict]:
    with session_scope() as session:
        query = session.query(ConversationRecord)
        if status:
            query = query.filter(ConversationRecord.status == status)
        query = query.order_by(ConversationRecord.updated_at.desc())
        return [_serialize(record) for record in query.all()]
