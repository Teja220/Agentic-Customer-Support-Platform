---
version: 2026-09
effective_date: 2026-09-01
---

# Duplicate Payment Policy

## Definition

A transaction may be considered a duplicate when all of the following hold:

1. Both transactions belong to the same customer.
2. Both transactions were successful.
3. Both transactions have the same amount and currency.
4. Both correspond to the same product or subscription.
5. They occurred within 10 minutes of each other.
6. Neither transaction has previously been refunded.

Duplicate detection itself is performed deterministically by the system
(never estimated by the assistant) — this section only defines what counts.

## Refund authorization

Refund amount ≤ ₹1,000:
Automatic refund is permitted without human review.

Refund amount ₹1,001–₹5,000:
Human approval is required before the refund is issued.

Refund amount > ₹5,000:
Escalation to senior support is required; do not attempt automatic approval.

## Fraud carve-out

Suspected fraud must never be processed through the duplicate-payment
workflow, even if the transactions otherwise match the duplicate pattern
above. Fraud cases are routed to the fraud policy and a human fraud
reviewer instead.

## Customer communication

When a duplicate is confirmed and a refund is issued, clearly state the
transaction ID being refunded and the amount. Never claim a refund has
been processed unless the payment service has confirmed success.
