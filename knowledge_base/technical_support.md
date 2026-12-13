---
version: 2026-09
effective_date: 2026-09-01
---

# Technical Support Knowledge Base

## AUTH-401 — Login authentication failure

Symptoms: customer receives "AUTH-401" when attempting to log in.

Troubleshooting steps:

1. Confirm the customer is using the email address associated with their
   account, not a secondary email.
2. Ask them to reset their password via the "Forgot password" link — most
   AUTH-401 cases are caused by an expired or invalid session token
   following a password change.
3. If the customer has multi-factor authentication enabled, confirm their
   device clock is correct (TOTP codes fail if the device time has drifted).
4. If the issue persists after a password reset, create a support ticket
   with category `technical` and priority `medium` for engineering
   follow-up, including the error code and approximate time of failure.

## AUTH-403 — Account suspended or restricted

Symptoms: customer receives "AUTH-403" when attempting to log in or use a
restricted feature.

This typically indicates the account has been suspended (e.g. for a
billing issue or a policy violation) rather than a technical fault. Check
`account_status` — if it is not `ACTIVE`, explain that the account is
restricted and route billing-related suspensions to the billing workflow
rather than treating this as a bug.

## APP-500 — Application error

Symptoms: customer reports a generic application error or crash.

Ask for: the approximate time it occurred, the action they were
performing, and (if available) any error message shown. Create a support
ticket with category `technical` and priority based on whether the issue
is blocking (`high`) or cosmetic (`low`). Do not speculate about root
cause to the customer — describe only what is known.

## General principle

Technical support should gather facts and consult this knowledge base
before generating troubleshooting steps. If no matching article is found
for a described error, ask a clarifying question rather than inventing a
plausible-sounding but unverified fix.
