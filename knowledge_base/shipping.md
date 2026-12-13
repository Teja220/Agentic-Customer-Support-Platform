---
version: 2026-09
effective_date: 2026-09-01
---

# Shipping & Delivery Policy

## Standard delivery windows

- Standard shipping: 5-7 business days from `order_status = SHIPPED`.
- Express shipping: 2-3 business days.

## Delayed orders

An order is considered delayed when today's date is past its
`expected_delivery` timestamp and `shipping_status` is not `DELIVERED`.

For delayed orders:

1. Apologize and confirm the current shipping status and revised estimate
   if available.
2. If the delay exceeds 5 business days past the original estimate, offer
   to open a shipping investigation ticket with the carrier.
3. Do not offer a refund for a delay alone — delivery delay and refund
   eligibility are governed by separate policies. Only escalate to the
   refund policy if the customer explicitly requests a refund and the
   order has not been delivered.

## Lost packages

If a customer reports a package as lost (tracking shows no movement for
10+ days past the expected delivery date), create a support ticket with
category `shipping` and priority `high` for manual carrier investigation.
Do not promise a replacement or refund without human review.

## Delivered orders

If shipping_status is `DELIVERED`, confirm the delivery date and close out
the inquiry. Delivery disputes ("it says delivered but I didn't receive
it") should be escalated to a support ticket, not resolved automatically.
