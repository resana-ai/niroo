# 0007. Our own OIDC identity with phone and messenger sign-in

- Status: Accepted
- Date: 2026-10-08

## Context

Small business owners in Iran sign in with a phone number or straight from Telegram or Bale; few have work email. Without Resana Core's identity service Niroo still needs standard tokens for the web app, the bots, the MCP server and service-to-service calls.

## Decision

`niroo-identity` is a small OpenID Connect provider: authorization code with PKCE for the web app, client credentials for services, refresh tokens with reuse detection, RS256 keys stored in Postgres and published as JWKS. Owners prove a phone number with a one-time SMS code or by sharing their contact in the Telegram or Bale bot. The identity service keeps the owner's verified number because it sends the codes; every other service sees candidates' numbers only as keyed hashes or masked (`0912•••4567`), and logs scrub phone numbers, codes and tokens.

## Consequences

- Every service validates the same JWTs; delegates and agents get narrower scopes.
- We operate an auth service, so its abuse limits, key storage and SMS costs are ours to watch.
