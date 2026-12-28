# 0002. Run standalone with real integrations instead of a mocked platform

- Status: Accepted
- Date: 2026-10-08

## Context

The product design assumes Resana Core services (identity, messaging, approvals, payments, search). Those services are not available to this repository, and mocking them would hide the hardest parts of the product: sign-in, message delivery, payments and model calls.

## Decision

Niroo runs on its own by default (`platform = "standalone"`) and talks to real providers:

- its own OIDC identity service (see [0007](0007-own-oidc-identity-with-phone-and-messenger-sign-in.md)),
- Telegram and Bale bot APIs for messengers and Kavenegar for SMS,
- Zarinpal for payments,
- OpenRouter free models for language understanding and writing,
- a Whisper-compatible speech service for voice notes,
- S3-compatible storage for CVs and posters.

A `platform = "resana"` mode keeps the Core contracts (`/platform/v1`) for when Niroo runs inside Resana. Integrations sit behind small interfaces in `niroo_common.integrations`, and each one is exercised in tests against the provider's documented request and response formats.

## Consequences

- The compose stack and the end-to-end tests exercise real code paths, not stubs.
- Tests that need live providers are marked (`llm`, `live`) and run in their own workflows.
- We own more operational surface (bot tokens, SMS templates, payment callbacks), documented in the runbooks.
