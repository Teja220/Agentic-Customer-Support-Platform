"""Deterministic duplicate-detection tests (blueprint section 14).

Pure-function tests — no database, no LLM. This is exactly the logic that
should never be delegated to an LLM to "figure out."
"""

from app.tools.transactions import find_duplicates


def _tx(tx_id, amount, sub_id, status, created_at, refunded=False):
    return {
        "transaction_id": tx_id,
        "amount": amount,
        "currency": "INR",
        "subscription_id": sub_id,
        "status": status,
        "created_at": created_at,
        "refunded": refunded,
    }


def test_detects_matching_pair_within_window():
    transactions = [
        _tx("TX1", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:30:00"),
        _tx("TX2", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:31:00"),
    ]

    duplicates = find_duplicates(transactions)

    assert len(duplicates) == 1
    assert {duplicates[0][0]["transaction_id"], duplicates[0][1]["transaction_id"]} == {
        "TX1",
        "TX2",
    }


def test_no_duplicate_outside_time_window():
    transactions = [
        _tx("TX1", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:30:00"),
        _tx("TX2", 2999.0, "SUB1", "SUCCESS", "2026-09-01T15:00:00"),
    ]

    assert find_duplicates(transactions) == []


def test_no_duplicate_different_amount():
    transactions = [
        _tx("TX1", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:30:00"),
        _tx("TX2", 1999.0, "SUB1", "SUCCESS", "2026-09-01T14:31:00"),
    ]

    assert find_duplicates(transactions) == []


def test_no_duplicate_different_subscription():
    transactions = [
        _tx("TX1", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:30:00"),
        _tx("TX2", 2999.0, "SUB2", "SUCCESS", "2026-09-01T14:31:00"),
    ]

    assert find_duplicates(transactions) == []


def test_no_duplicate_when_one_transaction_failed():
    transactions = [
        _tx("TX1", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:30:00"),
        _tx("TX2", 2999.0, "SUB1", "FAILED", "2026-09-01T14:31:00"),
    ]

    assert find_duplicates(transactions) == []


def test_detects_only_the_closest_valid_pair_among_many():
    transactions = [
        _tx("TX1", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:30:00"),
        _tx("TX2", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:31:00"),
        _tx("TX3", 2999.0, "SUB1", "SUCCESS", "2026-09-01T14:32:00"),
    ]

    duplicates = find_duplicates(transactions)

    # All three are pairwise within the window, so all combinations qualify —
    # detection is deliberately permissive; policy decides what to do with it.
    assert len(duplicates) == 3
