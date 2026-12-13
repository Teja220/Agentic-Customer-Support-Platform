"""Chat endpoint (blueprint section 27).

The X-Customer-ID header is the ONLY source of truth for identity — see
app/nodes/identify_customer.py. Any customer_id in the JSON body is
accepted for parity with the blueprint's example payload but is never used
for authorization.
"""

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from app.graph.runner import start_or_continue_conversation
from app.services import audit
from app.tools.customers import get_customer_record

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    conversation_id: str
    message: str
    customer_id: str | None = None  # advisory only — see module docstring


@router.post("/chat")
def chat(
    request: ChatRequest,
    x_customer_id: str = Header(..., alias="X-Customer-ID"),
) -> dict:
    customer = get_customer_record(x_customer_id)
    if not customer.get("found"):
        raise HTTPException(status_code=401, detail="Unknown or unauthenticated customer")

    if request.customer_id and request.customer_id != x_customer_id:
        audit.record_event(
            conversation_id=request.conversation_id,
            customer_id=x_customer_id,
            event_type=audit.AUTHORIZATION_DENIED,
            details={
                "reason": "request body customer_id did not match X-Customer-ID header",
                "body_customer_id": request.customer_id,
                "authenticated_customer_id": x_customer_id,
            },
        )

    return start_or_continue_conversation(
        conversation_id=request.conversation_id,
        authenticated_customer_id=x_customer_id,
        message=request.message,
    )
