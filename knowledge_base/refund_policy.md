---
version: 2026-09
effective_date: 2026-09-01
---

# General Refund Policy

## Eligibility

A transaction is eligible for a refund when:

1. The transaction status is `SUCCESS`.
2. The transaction has not already been refunded.
3. The refund request is made by the customer who owns the transaction.
4. The requested refund amount does not exceed the original transaction amount.

Refunds for failed (`FAILED`) transactions are never issued — no money was
captured, so there is nothing to return. Direct the customer to retry
payment or check their payment method instead.

## Approval tiers

The same tiers as the duplicate-payment policy apply to all refund
reasons, not only duplicates:

| Refund amount   | Approval required            |
| --------------- | ----------------------------- |
| ≤ ₹1,000         | None — automatic               |
| ₹1,001 – ₹5,000  | Human support agent approval   |
| > ₹5,000         | Senior support escalation      |

## Partial refunds

Partial refunds (an amount less than the full transaction amount) follow
the same approval tiers based on the requested amount, not the original
transaction amount.

## Non-refundable situations

- Subscription usage beyond the current billing period cannot be
  retroactively refunded except in cases of billing error (see
  duplicate_payment.md).
- Refund requests older than 90 days from the transaction date require
  senior support review regardless of amount.
