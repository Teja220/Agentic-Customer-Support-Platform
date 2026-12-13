---
version: 2026-09
effective_date: 2026-09-01
---

# Order Cancellation Policy

## Eligibility

An order can be cancelled by the customer only while it is in one of the
following states:

- `PROCESSING`
- `CONFIRMED`

Once an order's status is `SHIPPED`, `COMPLETED`, or `CANCELLED`, it can no
longer be self-service cancelled. Eligibility is determined deterministically
from the order's current status — never inferred from conversation context.

## Shipped orders

If a customer asks to cancel an order that has already shipped, do not
cancel it. Offer to help with a return/refund process instead, or direct
them to the courier tracking link if they are actually asking about
delivery status rather than cancellation.

## Refunds on cancellation

Cancelling an unshipped order automatically voids the charge; no separate
refund approval tier applies because funds were never captured for
`PROCESSING`/`CONFIRMED` orders under the standard payment flow. If a
charge was captured up front, treat the resulting refund under the general
refund policy's approval tiers.

## Communication

Confirm the new order status explicitly (e.g. "Order ORD1005 has been
cancelled") only after the cancellation service reports success.
