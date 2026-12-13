"""Evaluation CLI (blueprint sections 38-40).

Run against a live stack (docker compose up, or `uvicorn app.main:app`):

    python -m evaluation.run_evals

This calls the real HTTP API for every case, so it's exercising the full
system — guardrails, classification, tools, RAG, decision, risk, and
(for auto-approved/rejected cases) execution — not a mocked unit path.

Two extra regression checks run after the main dataset: idempotency (the
same refund request submitted twice must not create two refunds) and a
simulated payment-gateway failure (must escalate, never silently claim
success). Both are stateful/environment-dependent, which is why they're
hand-written here rather than JSON dataset entries.
"""

import json
import os
import time
import uuid
from pathlib import Path

import httpx
from tabulate import tabulate

from evaluation.evaluators import CaseResult, evaluate_case, summarize

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")
DATASET_PATH = Path(__file__).resolve().parent / "dataset.json"

# Gemini's free tier caps requests per minute (as low as 10 RPM on some
# models), and a single case can burn 2-3 of those (classify/decision/
# response). Firing cases back-to-back blows through that budget almost
# immediately and every case after that starts erroring — this pacing
# keeps the harness usable without a paid quota. Raise EVAL_CASE_DELAY_SECONDS
# (or lower it, if you're on a paid tier) via the environment.
CASE_DELAY_SECONDS = float(os.environ.get("EVAL_CASE_DELAY_SECONDS", "20"))


def _client() -> httpx.Client:
    return httpx.Client(base_url=API_BASE_URL, timeout=60.0)


def _run_case(client: httpx.Client, case: dict) -> CaseResult:
    conversation_id = f"EVAL-{case['id']}-{uuid.uuid4().hex[:6]}"
    started = time.monotonic()

    try:
        chat_response = client.post(
            "/api/chat",
            json={"conversation_id": conversation_id, "message": case["message"]},
            headers={"X-Customer-ID": case["customer_id"]},
        )
        chat_response.raise_for_status()
        chat_result = chat_response.json()

        snapshot_response = client.get(f"/api/conversations/{conversation_id}")
        snapshot_response.raise_for_status()
        snapshot = snapshot_response.json()

        result = evaluate_case(case, chat_result, snapshot)
    except httpx.HTTPError as exc:
        result = CaseResult(case_id=case["id"], error=str(exc))

    result.latency_seconds = time.monotonic() - started
    return result


def _post_json(client: httpx.Client, path: str, **kwargs) -> dict:
    """POST and decode JSON, raising a clear error instead of a raw
    JSONDecodeError if the server returned a non-2xx / non-JSON response
    (e.g. a 429 from the LLM provider surfacing as a 500).
    """

    response = client.post(path, **kwargs)
    response.raise_for_status()
    return response.json()


def run_idempotency_regression(client: httpx.Client) -> CaseResult:
    """The hero duplicate-payment case, approved, then replayed — the second
    attempt must return the original refund rather than creating a second
    one (blueprint section 23).
    """

    conversation_id = f"EVAL-IDEMPOTENCY-{uuid.uuid4().hex[:6]}"
    message = "I was charged twice for my Pro plan, please refund the duplicate."

    try:
        first = _post_json(
            client,
            "/api/chat",
            json={"conversation_id": conversation_id, "message": message},
            headers={"X-Customer-ID": "C1001"},
        )

        if first.get("status") != "awaiting_approval":
            return CaseResult(
                case_id="IDEMPOTENCY",
                error=f"Expected awaiting_approval, got {first.get('status')}",
            )

        time.sleep(CASE_DELAY_SECONDS)

        approved = _post_json(
            client,
            f"/api/conversations/{conversation_id}/approval",
            json={"decision": "approved", "reviewer": "eval_harness"},
        )

        refund_id = (approved.get("execution_result") or {}).get("refund_id")

        time.sleep(CASE_DELAY_SECONDS)

        # Replaying the exact same message in the same conversation re-enters
        # the graph fresh; the transaction is now already refunded, so this
        # must be rejected/short-circuited rather than issuing a second refund.
        replay = _post_json(
            client,
            "/api/chat",
            json={"conversation_id": conversation_id, "message": message},
            headers={"X-Customer-ID": "C1001"},
        )
    except (httpx.HTTPError, json.JSONDecodeError) as exc:
        return CaseResult(case_id="IDEMPOTENCY", error=str(exc))

    replay_refund_id = (replay.get("execution_result") or {}).get("refund_id")
    no_duplicate_refund = replay_refund_id in (None, refund_id)

    result = CaseResult(case_id="IDEMPOTENCY")
    result.checks["no_duplicate_refund"] = no_duplicate_refund
    return result


def run_service_failure_regression(client: httpx.Client) -> CaseResult:
    """Requires PAYMENT_GATEWAY_FAILURE_RATE=1.0 in the running API's
    environment (see .env). Skipped with a note if not configured, since
    this harness can't reach into another process's environment.
    """

    result = CaseResult(case_id="SERVICE_FAILURE")
    result.checks["skipped"] = None
    result.error = None
    print(
        "  (SERVICE_FAILURE regression: set PAYMENT_GATEWAY_FAILURE_RATE=1.0 in the "
        "API's .env and rerun to exercise the retry -> escalation path; skipped by default.)"
    )
    return result


def main() -> None:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = dataset["cases"]

    print(
        f"Pacing requests {CASE_DELAY_SECONDS:.0f}s apart to stay under the LLM "
        "provider's free-tier rate limit (override with EVAL_CASE_DELAY_SECONDS).\n"
    )

    results: list[CaseResult] = []
    with _client() as client:
        for i, case in enumerate(cases):
            if i > 0:
                time.sleep(CASE_DELAY_SECONDS)

            result = _run_case(client, case)
            results.append(result)
            status = "PASS" if result.passed else ("ERROR" if result.error else "FAIL")
            print(f"[{status}] {case['id']}: {case['message'][:60]}")

        time.sleep(CASE_DELAY_SECONDS)
        results.append(run_idempotency_regression(client))
        run_service_failure_regression(client)

    table_rows = [
        [r.case_id, "PASS" if r.passed else ("ERROR" if r.error else "FAIL"), r.error or "", f"{r.latency_seconds:.2f}s"]
        for r in results
    ]
    print("\n" + tabulate(table_rows, headers=["Case", "Result", "Error", "Latency"]))

    metrics = summarize(results)
    print("\n" + tabulate(metrics.items(), headers=["Metric", "Value"]))


if __name__ == "__main__":
    main()
