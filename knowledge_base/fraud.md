---
version: 2026-09
effective_date: 2026-09-01
---

# Fraud & Unrecognized Transaction Policy

## Scope

This policy governs any request where the customer states they do not
recognize a transaction, suspects account compromise, or reports
unauthorized activity. This is distinct from a duplicate-payment
complaint ("I was charged twice for something I did buy") — an
unrecognized-charge complaint ("I don't know what this charge is") is
always fraud, never billing, regardless of amount.

## Mandatory human review

No refund, cancellation, or account change may be executed automatically
for a fraud-flagged conversation, regardless of amount. The assistant's
tool access in the fraud workflow deliberately excludes refund and
account-modification tools — this is enforced at the capability level, not
only by instruction.

## Required actions

1. Confirm the transaction details (amount, date, merchant/description)
   with the customer without revealing other customers' data.
2. Create a support ticket with category `fraud` and priority `high` (or
   `critical` for amounts above ₹25,000) for the fraud review team.
3. Inform the customer their case has been escalated and provide the
   ticket ID. Do not promise a specific outcome or timeline for a refund.

## Account safety

If account compromise is suspected (e.g. the customer also reports they
did not initiate a login or password change), recommend the customer
change their password and mention the case has been flagged for security
review. Never ask the customer to repeat a password back in chat, and
never store one if they do.
