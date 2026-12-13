"""Human approval endpoint (blueprint section 28).

Resumes a conversation paused at approval_node's interrupt(). In a real
deployment `reviewer` would come from an authenticated support-agent
session rather than the request body — kept simple here since that's
outside this project's scope.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.graph.runner import resume_conversation

router = APIRouter(prefix="/api", tags=["approval"])


class ApprovalRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    reviewer: str


@router.post("/conversations/{conversation_id}/approval")
def submit_approval(conversation_id: str, request: ApprovalRequest) -> dict:
    return resume_conversation(
        conversation_id=conversation_id,
        decision=request.decision,
        reviewer=request.reviewer,
    )
