# 0013 · Niroo joins the Resana Hire Stack (Tier B)

- **Status:** accepted
- **Date:** 2026-11-06

## Context

Six Resana hiring products were built to run alone, each with its own stand-in for Resana Core.
Their integration points (Kadr's hire event, Pazira's draft from a Kadr or Fori hire, Moaref's
referral status, Ahanroba's "send to Kadr", the product gateway) were written against the Platform
API contract but had never met each other, and several did not line up: the tenant travelled in
the CloudEvents `tenantid` extension while consumers read it from the payload, `source_ref` was an
object on one side and a string on the other, and the gateway existed on no Core.

## Decision

All six products keep their standalone mode unchanged and gain an ecosystem mode on one shared
platform, vendored identically into every repository as `ecosystem/`:

- **Identity:** Keycloak (realm `resana`, Organizations) is the identity provider; Resana Core
  (Kadr's `apps/platform`) brokers it and stays the OIDC issuer every Tier A product trusts, so
  product scopes, `resana_actor`, audiences and organizations keep their Core semantics.
- **Tier A** (Kadr, Pazira, Moaref, Fori) run on the shared Core: they register their manifest at
  startup, publish CloudEvents to the shared Redpanda and read each other only through Core's
  gateway with short-lived, audience- and scope-limited tokens.
- **Tier B** (Ahanroba, Niroo) keep their own Core edition and sign-in; they use the stack's
  LiteLLM, and cross-product calls use a shared-Core client whose scopes come from an allow-list.
- **AI** goes through Core's AI module and LiteLLM aliases; **semantic search** through Core's
  vector API on Qdrant (PostgreSQL and a hashing embedder as fallbacks).

Niroo is a Tier B product: it keeps its own phone sign-in and identity service and sends every model call through the stack's LiteLLM (OpenAI-compatible; `OPENROUTER_URL` points at it), with the stack's model aliases, cache and budgets.

## Consequences

- One sign-in, one AI gateway with budgets and PII masking, one event backbone and one vector
  store for every product; a model or provider change is one line of LiteLLM configuration.
- The bundle is copied, not referenced: `ecosystem/scripts/vendor.sh` keeps the six copies equal,
  and `ecosystem/VERSION` says which one a repository carries.
- `ecosystem/tests/e2e/journey.py` is the contract test of the whole: it walks one hire from SSO
  through a partner transfer, the hire event, the gateway hand-over and the AI copilot.
- Tier B products do not share Core's sign-in yet; federating their Core editions with Keycloak is
  the next step.
