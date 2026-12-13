"""Streamlit UI (blueprint section 43) — two tabs:

- Customer: the chat experience a customer would actually see.
- Agent Console: a pending-work queue (awaiting approval / escalated) a
  human reviewer can browse without already knowing a conversation id,
  plus the detail view to approve/reject and inspect the audit trail.

Kept as tabs in one app for demo convenience; in production these would be
two separate authenticated surfaces.
"""

import os
import uuid

import httpx
import streamlit as st

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")

# Curated customers with a known, interesting scenario — surfaced first in
# the picker. The other ~93 seeded customers (blueprint section 5 + bulk
# generation in app/database/seed.py) are still reachable via the same
# picker, fetched from the customer directory below.
QUICK_DEMO_CUSTOMERS = {
    "C1001": "Rahul Sharma (PRO) — duplicate ₹2,999 charge",
    "C1002": "Ananya Iyer (ENTERPRISE) — duplicate ₹9,999, exceeds escalation limit",
    "C1003": "Vikram Nair (PRO) — suspected fraud, ₹48,000",
    "C1004": "Sneha Reddy (BASIC) — failed payment",
    "C1005": "Arjun Mehta (PRO) — cancelled subscription",
    "C1006": "Priya Desai (BASIC) — delayed order",
    "C1007": "Karan Kapoor (PRO) — delivered order",
}

STATUS_COLOR = {
    "awaiting_approval": "🟡",
    "escalated": "🔴",
    "resolved": "🟢",
    "rejected": "⚪",
    "needs_clarification": "🔵",
    "in_progress": "⚪",
}
RISK_COLOR = {"low": "🟢", "medium": "🟡", "high": "🔴"}

st.set_page_config(page_title="NovaStore Support", page_icon="🎧", layout="wide")


def _post(path: str, json: dict, customer_id: str | None = None) -> dict:
    headers = {"X-Customer-ID": customer_id} if customer_id else {}
    with httpx.Client(timeout=60.0) as client:
        response = client.post(f"{API_BASE_URL}{path}", json=json, headers=headers)
    response.raise_for_status()
    return response.json()


def _get(path: str) -> dict:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(f"{API_BASE_URL}{path}")
    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=60)
def _fetch_customer_directory() -> list[dict]:
    try:
        return _get("/api/customers")
    except httpx.HTTPError:
        return []


def _customer_options() -> dict[str, str]:
    """Quick-demo customers first (with their scenario blurb), then the
    rest of the seeded directory, so the picker stays useful with 100
    customers instead of just the 7 hand-authored ones.
    """

    options = dict(QUICK_DEMO_CUSTOMERS)
    for customer in _fetch_customer_directory():
        cid = customer["customer_id"]
        if cid not in options:
            options[cid] = f"{customer['name']} ({customer['plan'] or 'N/A'})"
    return options


customer_tab, agent_tab = st.tabs(["💬 Customer", "🖥️ Agent Console"])

# ---------------------------------------------------------------------------
# Customer tab
# ---------------------------------------------------------------------------
with customer_tab:
    st.title("🎧 NovaStore Support")

    customer_options = _customer_options()

    col1, col2 = st.columns([2, 1])
    with col1:
        customer_id = st.selectbox(
            "Customer",
            list(customer_options.keys()),
            format_func=lambda cid: f"{cid} — {customer_options[cid]}",
            key="customer_select",
        )
    with col2:
        if (
            "conversation_id" not in st.session_state
            or st.session_state.get("customer_id") != customer_id
        ):
            st.session_state["conversation_id"] = f"CONV-{uuid.uuid4().hex[:8].upper()}"
            st.session_state["customer_id"] = customer_id
            st.session_state["transcript"] = []
        st.text_input("Conversation ID", value=st.session_state["conversation_id"], disabled=True)

    if st.button("🔄 Start new conversation"):
        st.session_state["conversation_id"] = f"CONV-{uuid.uuid4().hex[:8].upper()}"
        st.session_state["transcript"] = []
        st.rerun()

    st.divider()

    for turn in st.session_state.get("transcript", []):
        avatar = "🧑" if turn["role"] == "user" else "🎧"
        with st.chat_message(turn["role"], avatar=avatar):
            st.write(turn["content"])
            if turn.get("pending_action"):
                action = turn["pending_action"]
                risk_emoji = RISK_COLOR.get(action.get("risk_level"), "⚪")
                amount = f"₹{action['amount']:,.2f}" if action.get("amount") else ""
                st.info(
                    f"**Awaiting approval** — {action.get('action')} {amount}  "
                    f"\n\n{risk_emoji} Risk: {action.get('risk_level', 'unknown')}. "
                    "A support agent needs to review this in the Agent Console tab "
                    "before it proceeds."
                )
            if turn.get("ticket"):
                st.warning(f"🎫 Support ticket created: `{turn['ticket'].get('ticket_id')}`")

    message = st.chat_input("Type your message...")
    if message:
        st.session_state["transcript"].append({"role": "user", "content": message})
        try:
            result = _post(
                "/api/chat",
                {"conversation_id": st.session_state["conversation_id"], "message": message},
                customer_id=customer_id,
            )
        except httpx.HTTPError as exc:
            result = {"message": f"Request failed: {exc}", "status": "error"}

        st.session_state["transcript"].append(
            {
                "role": "assistant",
                "content": result.get("message", "(awaiting human approval)"),
                "pending_action": result.get("pending_action"),
                "ticket": result.get("ticket"),
            }
        )
        st.rerun()

# ---------------------------------------------------------------------------
# Agent Console tab
# ---------------------------------------------------------------------------
with agent_tab:
    st.title("🖥️ SUPPORT AGENT CONSOLE")

    st.session_state.setdefault("console_conversation_id_input", "")

    def _select_for_review(conversation_id: str) -> None:
        st.session_state["console_conversation_id_input"] = conversation_id
        st.session_state["console_snapshot"] = _get(f"/api/conversations/{conversation_id}")

    top_col, refresh_col = st.columns([5, 1])
    top_col.subheader("📋 Pending queue")
    if refresh_col.button("🔄 Refresh queue"):
        st.rerun()

    try:
        awaiting = _get("/api/conversations?status=awaiting_approval")
    except httpx.HTTPError as exc:
        awaiting = []
        st.error(f"Couldn't load the pending queue: {exc}")

    if not awaiting:
        st.caption("Nothing is currently awaiting approval.")
    for item in awaiting:
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 3, 1])
            action = item.get("proposed_action") or {}
            amount = f"₹{action['amount']:,.2f}" if action.get("amount") else ""
            c1.markdown(
                f"**{item['customer_id']}** · {item.get('category')}/{item.get('subcategory')}"
            )
            c1.caption(item.get("last_message", "")[:120])
            c2.markdown(
                f"{RISK_COLOR.get(item.get('risk_level'), '⚪')} risk: "
                f"**{item.get('risk_level', 'unknown')}**  \n"
                f"Action: **{action.get('action', '—')}** {amount}"
            )
            if c3.button("Review →", key=f"review-{item['conversation_id']}"):
                _select_for_review(item["conversation_id"])
                st.rerun()

    st.subheader("🚨 Escalated tickets")
    try:
        escalated = _get("/api/conversations?status=escalated")
    except httpx.HTTPError as exc:
        escalated = []
        st.error(f"Couldn't load escalated conversations: {exc}")

    if not escalated:
        st.caption("No escalated conversations right now.")
    for item in escalated:
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 3, 1])
            ticket = item.get("ticket") or {}
            c1.markdown(
                f"**{item['customer_id']}** · {item.get('category')}/{item.get('subcategory')}"
            )
            c1.caption(item.get("last_message", "")[:120])
            c2.markdown(
                f"🎫 Ticket `{ticket.get('ticket_id', '—')}` · "
                f"priority: **{ticket.get('priority', '—')}**"
            )
            if c3.button("Inspect →", key=f"inspect-{item['conversation_id']}"):
                _select_for_review(item["conversation_id"])
                st.rerun()

    st.divider()
    st.subheader("🔍 Conversation detail")

    conversation_id = st.text_input(
        "Conversation ID",
        key="console_conversation_id_input",
    )

    if conversation_id and st.button("Load conversation"):
        st.session_state["console_snapshot"] = _get(f"/api/conversations/{conversation_id}")

    snapshot = st.session_state.get("console_snapshot")

    if snapshot and snapshot.get("conversation_id") == conversation_id:
        col1, col2, col3 = st.columns(3)
        col1.metric("Category", f"{snapshot.get('category')} / {snapshot.get('subcategory')}")
        col2.metric(
            "Risk", f"{RISK_COLOR.get(snapshot.get('risk_level'), '')} {snapshot.get('risk_level') or '—'}"
        )
        col3.metric(
            "Status",
            f"{STATUS_COLOR.get(snapshot.get('status'), '')} {snapshot.get('status') or '—'}",
        )

        pending = snapshot.get("pending_action")
        if pending:
            st.markdown("#### Proposed action")
            st.json(pending)

            reviewer = st.text_input("Reviewer name", value="support_agent_01")
            approve_col, reject_col = st.columns(2)
            if approve_col.button("✅ Approve", type="primary"):
                _post(
                    f"/api/conversations/{conversation_id}/approval",
                    {"decision": "approved", "reviewer": reviewer},
                )
                st.session_state["console_snapshot"] = _get(f"/api/conversations/{conversation_id}")
                st.rerun()
            if reject_col.button("❌ Reject"):
                _post(
                    f"/api/conversations/{conversation_id}/approval",
                    {"decision": "rejected", "reviewer": reviewer},
                )
                st.session_state["console_snapshot"] = _get(f"/api/conversations/{conversation_id}")
                st.rerun()
        else:
            st.info("No action currently awaiting approval for this conversation.")

        if snapshot.get("execution_result"):
            st.markdown("#### Execution result")
            st.json(snapshot["execution_result"])

        if snapshot.get("ticket"):
            st.markdown("#### Support ticket")
            st.json(snapshot["ticket"])

        st.markdown("#### Audit trail")
        for entry in snapshot.get("audit_trail", []):
            st.text(f"{entry['created_at']}  {entry['event_type']}  {entry.get('action') or ''}")
            if entry.get("details"):
                st.json(entry["details"], expanded=False)
    else:
        st.info(
            "Click **Review →** on a queued item above, or enter a conversation ID "
            "and click **Load conversation**."
        )
