"""Support ticket creation tool — used by fraud escalation, technical support
and failure-recovery paths.
"""

import uuid

from langchain_core.tools import tool

from app.database.connection import session_scope
from app.database.models import SupportTicket


def create_ticket_record(
    customer_id: str,
    category: str,
    priority: str,
    description: str,
) -> dict:
    ticket_id = f"TCKT-{uuid.uuid4().hex[:8].upper()}"

    with session_scope() as session:
        ticket = SupportTicket(
            ticket_id=ticket_id,
            customer_id=customer_id,
            category=category,
            priority=priority,
            description=description,
            status="OPEN",
        )
        session.add(ticket)

    return {
        "ticket_id": ticket_id,
        "category": category,
        "priority": priority,
        "status": "OPEN",
    }


@tool
def create_ticket(
    customer_id: str,
    category: str,
    priority: str,
    description: str,
) -> dict:
    """Create a support ticket for cases that need human follow-up
    (fraud review, unresolved technical issues, failed automated actions).
    """

    return create_ticket_record(customer_id, category, priority, description)
