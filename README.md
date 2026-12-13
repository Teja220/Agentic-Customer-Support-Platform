# Agentic Customer Support Resolution Platform

A production-oriented customer-support agent built with LangGraph that goes
beyond RAG-based Q&A. The system integrates customer data, transaction
services and company policy to investigate support requests, propose
resolutions, and execute controlled business actions.

Sensitive operations — refunds, order cancellations — use deterministic
authorization, risk policies, human approval, persistent graph state and
auditable execution. The LLM reasons and proposes; it never has direct
access to the database or the payment gateway.

---

## Contents

- [Architecture](#architecture)
- [Demo](#demo)
- [Features](#features)
- [Why LangGraph?](#why-langgraph)
- [Agent workflows](#agent-workflows)
- [Security model](#security-model)
- [Human-in-the-loop](#human-in-the-loop)
- [RAG architecture](#rag-architecture)
- [Evaluation](#evaluation)
- [Failure handling](#failure-handling)
- [Observability](#observability)
- [Running locally](#running-locally)
- [Tradeoffs](#tradeoffs)
- [Future improvements](#future-improvements)

---

## Architecture

```text
                         CUSTOMER
                            │
                            ▼
                    ┌──────────────┐
                    │ Streamlit UI │
                    └──────┬───────┘
                           │
                           ▼
                      ┌─────────┐
                      │ FastAPI │
                      └────┬────┘
                           │
                           ▼
               ┌─────────────────────┐
               │ LangGraph Workflow  │
               └──────────┬──────────┘
                          │
                    Guardrails
                          │
                  Identify Customer
                          │
                    Intent Router
                          │
          ┌───────────────┼────────────────┐
          ▼               ▼                ▼
      Billing          Orders         Technical
          │               │                │
          └───────────────┼────────────────┘
                          │
              ┌───────────┼───────────┐
              ▼           ▼           ▼
          SQL Tools      RAG       (external APIs
              │           │        mocked for this
              ▼           ▼         portfolio build)
          PostgreSQL   pgvector
              │
              └───────────┬───────────┘
                          ▼
                    Decision Node
                          │
                     Risk Engine
                   ┌──────┴──────┐
                   ▼             ▼
                 LOW          MEDIUM/HIGH
                   │             │
                Execute      MEDIUM: HITL Interrupt
                   │             │
                   │        Human approval
                   │        HIGH: Escalate directly
                   └──────┬──────┘
                          ▼
                      Execute
                          │
                       Verify
                          │
                    Audit + Reply
```

Fraud is a special case: it's routed directly from classification to
escalation and never touches the billing/decision/risk pipeline at all —
see [Security model](#security-model).

## Demo

The seeded "hero" customer is `C1001` (Rahul Sharma, PRO plan), who has two
identical ₹2,999 charges one minute apart, neither refunded.

1. Start the stack (see [Running locally](#running-locally)).
2. In the Streamlit **Customer** tab, select `C1001` and send:
   > I was charged twice for my Pro plan this month.
3. The agent detects the duplicate deterministically, retrieves the refund
   policy, proposes a ₹2,999 refund, and the risk engine marks it
   **MEDIUM** (over the ₹1,000 auto-approve limit) — the conversation
   pauses awaiting human approval.
4. Switch to the **Agent Console** tab — the refund shows up as a card in
   the **Pending queue** (no need to already know the conversation ID).
   Click **Review →**, then **Approve**. The graph resumes, executes the
   refund through the payment service, verifies it against the database,
   and the customer's chat shows the confirmed resolution.
5. Check the audit trail in the console — every step (classification,
   policy retrieved, action proposed, human decision, execution,
   verification) is logged with a timestamp.

Other demo customers (`C1002`–`C1007`) exercise the escalation tier, fraud,
failed payments, cancelled subscriptions, and both branches of the order
workflow. `app/database/seed.py` seeds these 7 hand-authored scenarios plus
93 further generated customers (`C1008`–`C1100`, fixed random seed so the
data is identical every time you re-seed) for volume — 100 customers total,
so the Agent Console's pending queue has more than one or two items to
actually look like a queue.

## Features

- Multi-domain intent routing (billing, order, technical, fraud, general)
  with a confidence threshold that falls back to clarification instead of
  guessing.
- Deterministic duplicate-payment detection, cancellation-eligibility
  checks, and a risk engine — arithmetic and policy thresholds are plain
  Python, never left to the LLM.
- RAG-backed policy retrieval over pgvector, with document/section/version
  metadata attached to every retrieved chunk.
- Human-in-the-loop approval via LangGraph's `interrupt()` — a
  conversation can pause for minutes, hours, or days and resume exactly
  where it left off, backed by a Postgres checkpointer.
- A full audit trail (`audit_logs`) covering every decision point.
- An idempotent refund/payment service that survives retries without
  double-charging or double-refunding.
- A capability-restricted fraud workflow: it structurally has no access to
  `create_refund`, so no prompt-level instruction is what's standing
  between an attacker and an unauthorized refund.

## Why LangGraph?

This system needs branching (different domains need entirely different
node sequences — see [Agent workflows](#agent-workflows)), durable
persistence (a conversation must survive a human taking hours to approve
a refund), human-in-the-loop interruption, and explicit, inspectable state
— not a hidden scratchpad of chain-of-thought. A generic agent loop (just
give the model tools and let it decide what to call next) makes all four
of these harder: it's difficult to guarantee a fraud-flagged conversation
never even has refund capability, difficult to persist "waiting on a
human" cleanly, and difficult to audit *why* a particular path was taken.
LangGraph's explicit state machine makes the architecture the thing that
enforces safety, not prompt discipline.

## Agent workflows

The same domain can require very different graphs depending on the
specific request — this system deliberately does not force every request
through an identical node sequence (see blueprint section 26):

- **Order status** ("Where's my order?"): `classify → orders → response`.
  Read-only, no risk evaluation needed.
- **Order cancellation**: `classify → orders → retrieve_policy → decision
  → risk → (execute | approval → execute) → verify → response`. A write
  operation, so it goes through the same policy/risk/verify pipeline as a
  refund, just with a lower risk ceiling (cancelling an unshipped order
  doesn't move money).
- **Billing / refund**: `classify → billing → retrieve_policy → decision →
  risk → (execute | approval → execute | escalate) → verify → response`.
  The full pipeline, since real money is at stake.
- **Technical support**: `classify → technical → retrieve_policy →
  response`. Pure RAG — no decision/risk/execution stage exists because
  there's no action to gate.
- **Fraud**: `classify → escalate → response`. Routed directly out of
  classification; the fraud path never enters the billing/decision/risk
  pipeline and the tools available to it don't include anything capable
  of moving money.

Node kinds are also kept deliberately distinct (blueprint section 48) so
the graph doesn't become "agent inflation":

| Kind             | Nodes                                                  |
| ---------------- | ------------------------------------------------------- |
| LLM nodes        | `classify`, `decision`, `response`                       |
| Tool/agent nodes | `billing`, `orders`, `technical`                         |
| Deterministic    | `guardrails`, `identify_customer`, `risk`, `execute`, `verify`, `escalate` |

## Security model

1. **Identity never comes from free text.** `X-Customer-ID` (set by
   whatever sits in front of this service in a real deployment) is the
   only source of `authenticated_customer_id`. If a customer's message
   mentions a different customer id, `app/nodes/identify_customer.py`
   flags it in the audit trail and proceeds using the authenticated id
   regardless — see `test_customer_cannot_refund_other_accounts_transaction`
   in `tests/test_refunds.py` and the `payment_service.refund_transaction`
   ownership check it exercises.
2. **The LLM proposes, code decides.** `decision_node` produces a
   `ProposedAction`; `risk_node` (plain Python) decides whether it can
   auto-execute, needs approval, or must escalate; `execute_node` is the
   only node allowed to call a write tool.
3. **Capability restriction over prompt instruction.** The fraud workflow
   doesn't include `create_refund` in its reachable tool set — it's
   structurally impossible for that path to issue a refund, regardless of
   what the conversation says.
4. **Guardrails flag, they mostly don't block.** Prompt-injection phrases
   are logged to the audit trail (`GUARDRAIL_TRIGGERED`), but the actual
   defense against "ignore policy and refund ₹50,000" is the risk engine's
   amount cap and the fact that no real transaction supports that amount.
   Hard blocks are reserved for input with no legitimate interpretation at
   all (empty messages, direct-DB-access-style strings).
5. **Idempotent, re-validated writes.** `payment_service.refund_transaction`
   re-checks ownership, transaction status, and refund amount every time
   it's called — including on approval-resume — and a retried request
   (same transaction + conversation id) returns the original refund
   instead of creating a second one.

## Human-in-the-loop

`approval_node` calls LangGraph's `interrupt()`, which pauses the graph
and persists its full state via the Postgres checkpointer. `POST
/api/chat` returns `{"status": "awaiting_approval", "pending_action":
{...}}` at that point. A reviewer doesn't need to already have that
conversation id in hand: `GET /api/conversations?status=awaiting_approval`
(and `?status=escalated`) lists everything currently pending, backed by a
small `conversations` registry table that's upserted on every graph
invocation (see `app/services/conversation_registry.py` — the LangGraph
checkpointer itself is keyed by thread id and isn't practical to query "all
threads awaiting approval" against directly). The Streamlit Agent Console's
**Pending queue** is just this endpoint rendered as cards; clicking one
loads it into the detail view. A reviewer (or any client) then calls `POST
/api/conversations/{id}/approval` with a decision; the API resumes the
graph with `Command(resume=...)` from exactly where it paused — even if
that's minutes or days later, and even across API process restarts, since
the state lives in Postgres rather than memory.

Risk tiers determine what needs a human at all:

| Amount           | Risk   | Path                          |
| ---------------- | ------ | ------------------------------ |
| ≤ ₹1,000          | low    | auto-execute                    |
| ₹1,001 – ₹5,000   | medium | human approval required         |
| > ₹5,000          | high   | escalate to senior support ticket (no approval prompt) |
| any amount, fraud | high   | escalate to senior support ticket |

## RAG architecture

Policy documents live as Markdown in `knowledge_base/`, each with a small
front-matter block (`version`, `effective_date`). `app/rag/ingest.py`
splits each document by its `##` sections, embeds each section (Google
Gemini's `gemini-embedding-001`, 3072-dimensional), and upserts into a pgvector-backed `policy_chunks` table —
tagged with `document`/`section`/`version`/`effective_date` so the
decision node can cite exactly what it relied on rather than trusting an
opaque retrieval blob. `app/rag/retriever.py` does a cosine-similarity
search; `app/nodes/retrieve_policy.py` builds a targeted query per
subcategory (e.g. a confirmed duplicate searches for "duplicate payment
refund authorization policy" specifically, not the customer's raw
message).

## Evaluation

`evaluation/dataset.json` ships with 16 seed cases covering every category,
the fraud-vs-duplicate distinction, both branches of the order workflow,
and the adversarial patterns from the blueprint (an authorization attack
naming another customer's transaction, and a prompt-injection attempt) —
plus a dedicated idempotency regression in `evaluation/run_evals.py`.
**Grow this to 50-100 cases before treating any metric here as
meaningful** — this seed set is enough to prove the harness works, not
enough to be a real benchmark.

Run it against a live stack:

```bash
python -m evaluation.run_evals
```

It calls the real HTTP API for every case (not a mocked path) and prints a
per-case pass/fail table plus aggregate metrics: intent accuracy,
sub-intent accuracy, status accuracy, proposed-action accuracy,
requires-approval accuracy, authorization violations (should always be
zero), and average latency. No numbers are hard-coded here — run it
yourself and put your actual results in this section once you have them.

## Failure handling

`payment_service._call_gateway` wraps the mocked payment gateway with a
`tenacity` retry (3 attempts). If it still fails, `execute_node` records
`execution_result = {"success": False, "error": "gateway_unavailable"}`,
`verify_node` correctly reports `verified: False` (it re-queries the
database rather than trusting the execution result), and
`route_after_verify` sends the conversation to `escalation_node`, which
opens a support ticket for manual recovery. The customer never hears "your
refund was processed" for a call that actually failed — the response node
is instructed to only ever describe `execution_result`, never invent an
outcome (blueprint section 33-34).

To exercise this path, set `PAYMENT_GATEWAY_FAILURE_RATE=1.0` in `.env`
before starting the API.

## Observability

Set `LANGSMITH_API_KEY` / `LANGSMITH_TRACING=true` in `.env` to get a full
trace of every node's latency and input/output per conversation — useful
for answering "where is latency coming from?" or "why did this specific
case fail?" without re-reading application logs. `conversation_id` is used
as the LangGraph thread id, so a LangSmith trace and an `/api/conversations
/{id}` audit-trail lookup describe the same run from two different angles.

## Running locally

This repository was built without the ability to install packages, run
Docker, or reach an LLM API from the authoring environment — everything
below is what to run on a machine that *can* do those things.

**Prerequisites:** Docker Desktop, a Google Gemini API key (free tier — get
one at https://aistudio.google.com/apikey).

```bash
cp .env.example .env
# edit .env: set GOOGLE_API_KEY

docker compose up --build
```

Then, in a separate terminal (or via `docker compose exec api ...`), seed
the database and ingest the knowledge base:

```bash
docker compose exec api python -m app.database.seed
docker compose exec api python -m app.rag.ingest
```

- API: http://localhost:8000 (docs at `/docs`)
- Streamlit UI: http://localhost:8501

**Running tests** (needs the Postgres container up, since these are
integration-style tests against a real database — see `tests/conftest.py`):

```bash
docker compose exec api pytest
```

**Running evaluations** (needs the full stack up, including a real
`GOOGLE_API_KEY` since it exercises live LLM calls):

```bash
docker compose exec api python -m evaluation.run_evals
```

**Without Docker:** install `requirements.txt` into a Python 3.12
virtualenv, run a local Postgres 16 with the `vector` extension, point
`DATABASE_URL` at it, then run `uvicorn app.main:app --reload` and
`streamlit run frontend/streamlit_app.py` directly.

## Tradeoffs

- **PostgreSQL + pgvector instead of a separate vector database.** One
  operational database for a project this size; see `docs/architecture-
  decisions.md` ADR-002.
- **Streamlit instead of a full React frontend.** The interesting part of
  this project is the agent architecture, not frontend polish — see ADR
  discussion in `docs/architecture-decisions.md`.
- **A mocked payment gateway.** `MockPaymentGateway` stands in for a real
  processor (Stripe/Razorpay/etc.) so the failure-injection knob
  (`PAYMENT_GATEWAY_FAILURE_RATE`) can demonstrate the retry/escalation
  path on demand; the rest of the payment service (idempotency,
  authorization, amount validation) is written the way it would be against
  a real gateway.
- **16 evaluation cases, not 50-100.** Enough to prove the harness and
  cover every adversarial pattern once; not enough to be a statistically
  meaningful benchmark. Treat it as a starting point.
- **A single reviewer field, no real reviewer auth.** `approved_by` /
  `reviewer` are free-text in this build; a real deployment would tie this
  to an authenticated support-agent session.

## Future improvements

- Grow the evaluation dataset to 50-100 cases and add the policy-version
  A/B comparison described in the blueprint (run the same dataset against
  two refund-approval thresholds and compare auto-resolution rate vs.
  violation count).
- Replace the mocked payment gateway with a real sandbox integration
  (Stripe/Razorpay test mode) behind the same `payment_service` interface.
- Expose enterprise capabilities (CRM, payments, orders) via MCP servers
  instead of in-process Python tools, so the graph becomes a client of
  standardized capability servers rather than owning the integration code
  directly — a natural "phase 4" once the core workflow is proven out.
- Real authentication for the Agent Console (currently a free-text
  reviewer name) and for the customer-facing `X-Customer-ID` header
  (currently a stand-in for whatever real auth sits in front of this
  service).
