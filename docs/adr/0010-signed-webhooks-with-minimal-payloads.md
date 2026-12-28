# 0010. Signed webhooks with minimal payloads

- Status: Accepted
- Date: 2026-10-21

## Context

Businesses on the Plus plan want their HR or payroll software to follow each hire. The product spec lists the five public `niroo.*` events for this and requires that webhooks carry only ids and statuses, are signed with `Resana-Signature` and `Resana-Event-Id`, and are retried for up to 24 hours. In standalone mode there is no Resana `integrations` service to deliver them, so Niroo delivers them itself.

## Decision

- When a Plus business emits a public event, the same transaction stores a `webhook_events` row with a minimal envelope built by `niroo_common.contracts.webhook_data`. Ad titles, candidate names, phone numbers and free text never enter it.
- The API's minute sweep fans each event out to the business's active subscriptions (`webhook_deliveries`, unique per subscription and event) and posts the due ones. A failed delivery waits 30 seconds, then twice as long each time, at most two hours, and is given up after 24 hours, when the owner is told once.
- Each subscription's signing secret is derived as an HMAC of its id with the service's link secret, so it is never stored; it is shown once when the webhook is created. The signature is `t=<unix>,v1=<hex>` over `"<t>." + body`, verified by `niroo_common.signing.verify`.
- Targets must be `https` and resolve only to public addresses; the check runs when the webhook is created and again before every delivery, which also covers DNS changes. Redirects are not followed. Development and tests may allow private `http` targets through `NIROO_API_WEBHOOKS_ALLOW_PRIVATE`.
- At most five webhooks per business; only the owner manages them.

## Consequences

- Rotating a secret means deleting the webhook and adding it again.
- Delivery latency is up to a minute, the sweep interval; webhooks are for synchronisation, not real-time control.
- A receiver behind a private network needs a public https endpoint or a relay.
