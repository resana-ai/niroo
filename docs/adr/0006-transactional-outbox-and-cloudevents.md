# 0006. Transactional outbox and CloudEvents on Kafka

- Status: Accepted
- Date: 2026-10-08

## Context

Publishing an ad, closing a hire or recording a hire has effects in other services (channel posts, shortlist building, closing ads, data-subject requests). Calling those services inside the request would couple their availability to the owner's click.

## Decision

The API writes domain events (`niroo.hire.started`, `niroo.job.published`, `niroo.shortlist.ready`, `niroo.candidate.status_changed`, `niroo.hire.completed`, ...) to an outbox table in the same transaction as the change. A relay publishes them as CloudEvents to Kafka topics (`niroo.hire`, `niroo.job`, `niroo.screening`, `niroo.dsr`, plus `niroo-int.*` for internal work). Consumers in the API, agent and sourcing services are idempotent and keyed by event id.

## Consequences

- A change is never committed without its event, and an event is never published for a rolled-back change.
- Consumers can be replayed from Kafka after an incident.
- Event delivery is asynchronous: tests wait on outcomes rather than calls, and lag is monitored (see [consumer-lag.md](../runbooks/consumer-lag.md)).
