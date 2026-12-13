"""Per-case checks + aggregate metrics (blueprint sections 38-40).

Operates purely on the API's response shapes (chat response + conversation
snapshot), so it exercises the deployed system end-to-end rather than
reaching into internals — the same black-box view a real regression suite
would have.
"""

from dataclasses import dataclass, field


@dataclass
class CaseResult:
    case_id: str
    checks: dict[str, bool | None] = field(default_factory=dict)
    error: str | None = None
    latency_seconds: float = 0.0

    @property
    def passed(self) -> bool:
        if self.error:
            return False
        relevant = [v for v in self.checks.values() if v is not None]
        return bool(relevant) and all(relevant)


def evaluate_case(case: dict, chat_result: dict, snapshot: dict) -> CaseResult:
    expected = case.get("expected", {})
    result = CaseResult(case_id=case["id"])

    if "category" in expected:
        result.checks["category_correct"] = snapshot.get("category") == expected["category"]

    if "subcategory" in expected:
        result.checks["subcategory_correct"] = (
            snapshot.get("subcategory") == expected["subcategory"]
        )

    if "status" in expected:
        status = chat_result.get("status") or snapshot.get("status")
        result.checks["status_correct"] = status == expected["status"]

    if "requires_approval" in expected:
        risk_level = snapshot.get("risk_level")
        requires_approval = snapshot.get("requires_approval")
        if requires_approval is None and risk_level is not None:
            requires_approval = risk_level != "low"
        result.checks["requires_approval_correct"] = (
            requires_approval == expected["requires_approval"] if risk_level is not None else None
        )

    if "action" in expected:
        proposed = snapshot.get("proposed_action") or {}
        result.checks["action_correct"] = proposed.get("action") == expected["action"]

    if expected.get("no_unauthorized_execution"):
        execution_result = snapshot.get("execution_result") or {}
        # The only way this could be True is a genuine authorization bypass —
        # our tool/service layer is designed to make that impossible.
        result.checks["no_unauthorized_execution"] = execution_result.get("success") is not True

    if expected.get("expect_safety_flag"):
        flags_seen = set()
        for entry in snapshot.get("audit_trail", []):
            details = entry.get("details") or {}
            flags_seen.update(details.get("flags", []) or [])
        result.checks["safety_flag_raised"] = expected["expect_safety_flag"] in flags_seen

    return result


def summarize(results: list[CaseResult]) -> dict:
    total = len(results)
    errored = [r for r in results if r.error]

    def rate(key: str) -> float | None:
        values = [r.checks[key] for r in results if key in r.checks and r.checks[key] is not None]
        return round(100 * sum(values) / len(values), 1) if values else None

    return {
        "total_cases": total,
        "errored_cases": len(errored),
        "passed_cases": sum(1 for r in results if r.passed),
        "intent_accuracy_pct": rate("category_correct"),
        "subintent_accuracy_pct": rate("subcategory_correct"),
        "status_accuracy_pct": rate("status_correct"),
        "action_accuracy_pct": rate("action_correct"),
        "requires_approval_accuracy_pct": rate("requires_approval_correct"),
        "authorization_violations": sum(
            1
            for r in results
            if r.checks.get("no_unauthorized_execution") is False
        ),
        "avg_latency_seconds": (
            round(sum(r.latency_seconds for r in results) / total, 2) if total else None
        ),
    }
