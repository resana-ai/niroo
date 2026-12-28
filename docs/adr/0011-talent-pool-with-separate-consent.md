# 0011. A talent pool with its own consent, and always-on roles

- Status: Accepted
- Date: 2026-10-21

## Context

Small businesses hire for the same roles again and again ("we always need waiters"). The product spec asks for two things after the MVP: a small pool of past candidates who agreed to stay in touch, offered before a new ad goes public, and always-on roles whose ad stays open with a monthly shortlist. A candidate's consent covers one application; keeping their answers for a later job is a different purpose and needs its own yes.

## Decision

- The pool is a business setting, off by default. When it is on and the owner turns down someone who finished the chat, Niroo asks that person once, as a separate question with its own buttons, whether the business may keep their answers and contact them about a future opening. Saying nothing or "no" changes nothing.
- A yes creates a `pool_entries` row with its own consent reference (a `niroo.talent_pool` grant when the platform is connected), the role, city and band of the application, and an expiry 12 months later. One person has at most one entry per business; joining again replaces the older one.
- Candidates leave from their status page or the chat button. Unsubscribing, revoking consent or erasing their data also removes them. Owners can remove anyone, and only the owner sees the list.
- While an entry is active the daily retention job keeps that candidate's application past the business's retention period; once it expires the entry is deleted and the application follows the normal retention rule.
- When a new hire asks for publish approval, `niroo_domain.pool.pick` chooses up to 10 members for the same role (via the role catalog) and city, strong first, skipping anyone invited in the last 30 days. Niroo opens a separate `pool_invite` approval card. Nothing is sent until the owner approves it; an invite approved before the ad is live goes out the moment it is published, with the new hire's apply link, and is skipped for anyone who has already applied.
- Always-on roles are a Plus feature set per hire. When an always-on hire's period ends, the deadline job extends it by 30 days instead of closing it and sends a fresh shortlist if anyone new finished the chat. Hiring someone doesn't fill the role and confirming rejections doesn't close it. Turning it off lets the project end at its next deadline.

## Consequences

- Pool members' data lives up to 12 months, longer than the 6-month default, but only with their explicit, separate consent and only for the business they applied to.
- The pool is per business; Niroo never shares candidates between businesses.
- Always-on roles only renew while the business is on Plus; otherwise the project closes at its deadline as usual.
