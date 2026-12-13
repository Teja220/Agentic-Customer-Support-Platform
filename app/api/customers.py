"""Customer directory — UI-only (populates the Streamlit customer picker).

Not part of the agent's own capability surface; see
app/tools/customers.py::list_customers_record for why this is
deliberately not a tool the LLM can call.
"""

from fastapi import APIRouter

from app.tools.customers import list_customers_record

router = APIRouter(prefix="/api", tags=["customers"])


@router.get("/customers")
def list_customers() -> list[dict]:
    return list_customers_record()
