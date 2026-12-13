# Architecture Decision Records

## ADR-001 — LangGraph instead of a generic agent loop

**Context:** The system needs branching workflows per domain (order status
vs. order cancellation vs. refund vs. fraud all need different node
sequences — see README "Agent workflows"), a conversation that can pause
for human approval for an arbitrary length of time, and state that's
inspectable fact-by-fact rather than buried in a chain-of-thought
transcript.

**Decision:** Use LangGraph's explicit `StateGraph` with a typed
`SupportState`, conditional edges, and `interrupt()` for human-in-the-loop,
backed by a Postgres checkpointer.

**Consequences:** More upfront structure than "give the model some tools
and a while-loop," but branching, persistence, recovery, and auditability
all come from the graph definition itself rather than prompt engineering.
The tradeoff is more code to wire (14 nodes, ~10 conditional edges) versus
a generic loop's near-zero orchestration code.

## ADR-002 — PostgreSQL + pgvector instead of a separate vector database

**Context:** The system needs both relational data (customers,
transactions, orders, refunds — see `app/database/models.py`) and vector
search over policy documents (`app/rag/`).

**Decision:** One PostgreSQL instance for both, using the `pgvector`
extension for `policy_chunks.embedding`, rather than a dedicated vector
database (Pinecone, Weaviate, etc.).

**Consequences:** One fewer moving part to operate, back up, and secure
for a system at this scale — relational and vector data live in the same
transactional boundary, which also means a refund and its audit log commit
atomically with the same guarantees as, say, a policy re-ingestion. At
much larger scale (tens of millions of vectors, high-QPS ANN search) a
dedicated vector store with more advanced indexing would likely win; that
crossover point is well beyond this project's scope.

## ADR-003 — Deterministic financial controls, not prompt instructions

**Context:** An LLM can be prompt-injected, can hallucinate a plausible
-sounding but wrong transaction id, or can simply be wrong about arithmetic
(e.g. "these two amounts are the same" when they aren't). Financial
actions can't inherit that failure mode.

**Decision:** The LLM only ever produces a `ProposedAction`
(`app/graph/schemas.py`). Every actual constraint — duplicate detection
(`app/tools/transactions.py::find_duplicates`), risk tiering
(`app/services/risk_engine.py`), and the write itself
(`app/services/payment_service.py::refund_transaction`) — is plain Python
that re-validates from scratch, independent of what the LLM believes.

**Consequences:** A compromised or confused LLM can propose something
wrong, but it cannot make it happen. The cost is that every new
action type needs its own deterministic risk/execution logic rather than
"the agent figures it out" — a real cost, but one this project treats as
the entire point of the exercise (see README "Security model").

## ADR-004 — Specialist tool access per workflow

**Context:** Telling a fraud-handling prompt "never issue a refund" is
only as reliable as the prompt — a sufficiently adversarial or malformed
conversation could still reach the tool.

**Decision:** The fraud workflow's node (`app/nodes/escalation.py`) never
imports or has access to `create_refund` — it can only call
`get_recent_transactions`, `retrieve_policy`, and `create_ticket`. The
same principle applies elsewhere: `app/tools/` functions are the only
boundary the graph's LLM-driven decisions cross to touch data or systems.

**Consequences:** Capability restriction is enforced by what's importable
in a given code path, not by instruction-following. This is strictly
stronger but means each workflow's node needs to be deliberately scoped
rather than sharing one generic "give the model all the tools" node.

## ADR-005 — Human-in-the-loop for medium/high-risk actions only

**Context:** Every refund requiring a human click doesn't scale, but every
refund auto-approving is a real financial risk.

**Decision:** A three-tier risk model (`app/services/risk_engine.py`):
auto-execute below ₹1,000, human approval between ₹1,001-₹5,000
(`approval_node`'s `interrupt()`), and direct escalation to a senior
-support ticket above ₹5,000 or for anything fraud-flagged (no approval
prompt at all — that tier isn't "approve or reject," it's "this needs a
specialist").

**Consequences:** Balances automation against financial risk instead of
picking one extreme. The specific thresholds (₹1,000 / ₹5,000) are
configuration (`app/config.py`), not hard-coded, so they can be tuned —
and the blueprint's suggested policy-version A/B comparison (run the
eval dataset against two threshold sets, compare auto-resolution rate vs.
violation count) is possible without touching code.
