# 0005. A human approves every outward action

- Status: Accepted
- Date: 2026-10-08

## Context

Niroo acts for a business: it publishes ads, writes to candidates, invites them to interviews and sends results. Mistakes here reach real people and cannot be taken back.

## Decision

Every action that goes outside the business (publishing, invitations, rejections, hires, SMS links) is a `PendingAction` that becomes an approval card in the web app, Telegram or Bale. Only a human owner or a delegate with the matching power can approve; agent tokens get `403 requires-human`. Owners can allow low-risk actions to run automatically through autonomy settings, and every automatic action is still logged and undoable for a short time. Decisions are idempotent, and stale cards have no second effect.

## Consequences

- Hiring decisions are always traceable to a named person in the activity log.
- The product is slower than full automation when owners do not respond, so reminders and daily digests matter.
