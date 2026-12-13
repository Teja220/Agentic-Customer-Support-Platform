"""Structured audit trail (blueprint section 32).

Every node that makes or changes a decision calls `record_event` so the
full trajectory of a conversation — classification, policy retrieved,
action proposed, human decision, execution result — can be reconstructed
later for debugging or compliance review.
"""

from app.database.connection import session_scope
from app.database.models import AuditLog

# Canonical event types. Nodes should use these constants rather than
# free-form strings so evaluators/audits can query reliably.
INTENT_CLASSIFIED = "INTENT_CLASSIFIED"
POLICY_RETRIEVED = "POLICY_RETRIEVED"
ACTION_PROPOSED = "ACTION_PROPOSED"
RISK_EVALUATED = "RISK_EVALUATED"
HUMAN_APPROVAL_REQUESTED = "HUMAN_APPROVAL_REQUESTED"
HUMAN_APPROVAL = "HUMAN_APPROVAL"
ACTION_EXECUTED = "ACTION_EXECUTED"
ACTION_VERIFICATION = "ACTION_VERIFICATION"
ESCALATED = "ESCALATED"
GUARDRAIL_TRIGGERED = "GUARDRAIL_TRIGGERED"
AUTHORIZATION_DENIED = "AUTHORIZATION_DENIED"
CONVERSATION_RESOLVED = "CONVERSATION_RESOLVED"


def record_event(
    conversation_id: str,
    customer_id: str | None,
    event_type: str,
    action: str | None = None,
    details: dict | None = None,
) -> dict:
    with session_scope() as session:
        entry = AuditLog(
            conversation_id=conversation_id,
            customer_id=customer_id,
            event_type=event_type,
            action=action,
            details=details or {},
        )
        session.add(entry)
        session.flush()
        return {
            "event_type": entry.event_type,
            "action": entry.action,
            "details": entry.details,
            "created_at": entry.created_at.isoformat(),
        }


def get_audit_trail(conversation_id: str) -> list[dict]:
    with session_scope() as session:
        entries = (
            session.query(AuditLog)
            .filter(AuditLog.conversation_id == conversation_id)
            .order_by(AuditLog.created_at.asc())
            .all()
        )
        return [
            {
                "event_type": e.event_type,
                "action": e.action,
                "details": e.details,
                "created_at": e.created_at.isoformat(),
            }
            for e in entries
        ]
