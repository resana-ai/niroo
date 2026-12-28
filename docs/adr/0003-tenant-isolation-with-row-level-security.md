# 0003. Isolate businesses with Postgres row-level security

- Status: Accepted
- Date: 2026-10-08

## Context

Every business sees only its own hires, candidates, conversations and decisions. A forgotten `WHERE business_id = ...` in one query would leak candidates' personal data between businesses.

## Decision

Every tenant table in `niroo_api` has row-level security enabled **and forced**, with a policy comparing the row's `tenant_id` to `current_setting('app.tenant_id')`. The API connects as the non-superuser role `niroo`, and each request opens its transaction with `set_config('app.tenant_id', <business>, true)`. System jobs use an explicit system tenant.

## Consequences

- Isolation does not depend on every query being written correctly; integration tests prove that one business cannot read another's rows.
- Migrations and restores must keep policies and table owners intact (see [database.md](../runbooks/database.md)).
- Cross-tenant reports run as the system tenant only inside jobs, never from user requests.
