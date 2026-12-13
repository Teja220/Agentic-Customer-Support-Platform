---
version: 2026-09
effective_date: 2026-09-01
---

# Subscription Policy

## Plans

- `BASIC`, `PRO`, `ENTERPRISE` — billed monthly on `next_billing_date`.

## Cancelling a subscription

Cancelling a subscription stops future billing as of the next billing
date; it does not retroactively refund past charges. Past-charge refunds
are governed by the general refund policy.

A subscription whose `status` is already `CANCELLED` cannot be cancelled
again — inform the customer it is already inactive rather than attempting
the action a second time.

## Past-due subscriptions

A subscription with `status = PAST_DUE` indicates the most recent renewal
payment failed. Do not treat a past-due subscription's failed transaction
as a duplicate-payment or fraud case by default — direct the customer to
update their payment method, and offer to retry the charge.

## Plan changes

Upgrades take effect immediately with a prorated charge; downgrades take
effect at the next billing cycle. Plan-change requests that are ambiguous
about timing should be clarified with the customer before any action is
proposed.
