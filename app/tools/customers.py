"""Customer lookup tool (blueprint section 12).

Only ever called with the *authenticated* customer id — see
app/nodes/identify_customer.py — never with an id parsed out of free text.
"""

from langchain_core.tools import tool

from app.database.connection import session_scope
from app.database.models import Customer


def get_customer_record(customer_id: str) -> dict:
    """Plain-Python lookup, reused by the @tool wrapper and by other nodes/tests."""

    with session_scope() as session:
        customer = session.get(Customer, customer_id)

        if not customer:
            return {"found": False}

        return {
            "found": True,
            "customer_id": customer.customer_id,
            "name": customer.name,
            "plan": customer.plan,
            "account_status": customer.account_status,
        }


@tool
def get_customer(customer_id: str) -> dict:
    """Retrieve a customer profile using their authenticated customer ID.

    Returns only the fields needed for support decisions (name, plan,
    account status) — never raw PII such as email beyond what's necessary.
    """

    return get_customer_record(customer_id)


def list_customers_record() -> list[dict]:
    """Directory listing for the UI's customer picker only — deliberately
    NOT a @tool. The agent has no legitimate reason to enumerate every
    customer in the system; only get_customer (single, authenticated
    lookup) is exposed to the LLM.
    """

    with session_scope() as session:
        customers = session.query(Customer).order_by(Customer.customer_id.asc()).all()
        return [
            {
                "customer_id": c.customer_id,
                "name": c.name,
                "plan": c.plan,
                "account_status": c.account_status,
            }
            for c in customers
        ]
