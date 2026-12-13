"""Technical-support node (blueprint section 35).

Deliberately small: extract an error code deterministically (if present)
and let the shared retrieve_policy node do the actual KB search. This
demonstrates plain RAG sitting next to the heavier agentic billing/order
workflows, without overbuilding a dedicated technical "agent".
"""

import re

from app.graph.state import SupportState

ERROR_CODE_PATTERN = re.compile(r"\b([A-Z]{3,5}-\d{3})\b")


def technical_node(state: SupportState) -> dict:
    messages = state.get("messages", [])
    last_text = getattr(messages[-1], "content", "") if messages else ""

    match = ERROR_CODE_PATTERN.search(last_text.upper())
    error_code = match.group(1) if match else None

    return {"technical_error_code": error_code}
