# Niroo · Interfaces

[Introduction](index.md) · [Features](features.md) · [AI agents](agents.md) · **Interfaces** · [Deployment](deployment.md) · [فارسی](../fa/interfaces.md)

Compare a project with Fori staffing needs in Core. Use the Kadr export only after confirming the target opening and the candidates eligible for transfer.

<p align="center"><img src="../figures/connections.svg" alt="Service handoff and event delivery" width="496"></p>

Use the service base URL and audience-bound token for the target environment. Substitute identifiers from an authorized record. Inspect parameters, request fields and response types in the interactive reference before sending a request.

[Interactive reference](../../../apps/web/public/reference/index.html) · [Connections](../../explore.html?lang=en#connections) · [Filter tools](../../explore.html?lang=en#tools)

## Declared scopes

A dash means the public entry does not assert that flag. Verify effective permissions for the current session.

| Scope | Purpose | Assistant | Staff only |
| --- | --- | --- | --- |
| `niroo.internal` | — | — | — |
| `niroo.hires:read` | See hires | Yes | — |
| `niroo.hires:write` | Start and change hires | Yes | — |
| `niroo.candidates:read` | See candidates | Yes | — |
| `niroo.candidates:write` | Update candidates | — | — |
| `niroo.decisions:write` | Decide on candidates | — | — |
| `niroo.interviews:read` | See interviews | Yes | — |
| `niroo.interviews:write` | Schedule interviews | — | — |
| `niroo.approvals:write` | Approve the agent's actions | — | — |
| `niroo.settings:read` | See settings | — | — |
| `niroo.settings:write` | Change settings | — | — |
| `niroo.billing:write` | Pay for hires | — | — |
| `niroo.exports:write` | Export data | — | — |

## MCP tools

<p align="center"><img src="../figures/tools.svg" alt="Workflow, tools and verification" width="496"></p>

Each row names a tool and its declared class. Read the tool policy and approval steps before a change.

| Tool | Class | Activation indicated in the reference |
| --- | --- | --- |
| `niroo.cancel_hire` | `critical` | No |
| `niroo.change_business` | `critical` | No |
| `niroo.change_channel` | `critical` | No |
| `niroo.change_colleague` | `critical` | No |
| `niroo.change_interview` | `critical` | No |
| `niroo.change_settings` | `critical` | No |
| `niroo.delete_candidate` | `critical` | No |
| `niroo.forget` | `critical` | No |
| `niroo.invite_colleague` | `critical` | No |
| `niroo.invite_to_interviews` | `critical` | No |
| `niroo.message_candidate` | `critical` | No |
| `niroo.record_decision` | `critical` | No |
| `niroo.record_interview_outcome` | `critical` | No |
| `niroo.schedule_interview` | `critical` | No |
| `niroo.send_rejections` | `critical` | No |
| `niroo.undo_decision` | `critical` | No |
| `niroo.add_candidate` | `outward` | No |
| `niroo.answer_candidate_question` | `outward` | No |
| `niroo.publish_ad` | `outward` | No |
| `niroo.take_down_ad` | `outward` | No |
| `niroo.get_ad` | `read` | No |
| `niroo.get_availability` | `read` | No |
| `niroo.get_business` | `read` | No |
| `niroo.get_candidate` | `read` | No |
| `niroo.get_hire` | `read` | No |
| `niroo.get_hire_part` | `read` | No |
| `niroo.get_hire_summary` | `read` | No |
| `niroo.get_insights` | `read` | No |
| `niroo.get_my_notifications` | `read` | No |
| `niroo.get_plan` | `read` | No |
| `niroo.get_settings` | `read` | No |
| `niroo.get_shortlist` | `read` | No |
| `niroo.list_activity` | `read` | No |
| `niroo.list_approvals` | `read` | No |
| `niroo.list_candidate_questions` | `read` | No |
| `niroo.list_candidates` | `read` | No |
| `niroo.list_hires` | `read` | No |
| `niroo.list_interviews` | `read` | No |
| `niroo.list_talent_pool` | `read` | No |
| `niroo.search_records` | `read` | No |
| `niroo.add_candidate_note` | `write` | No |
| `niroo.ask_niroo` | `write` | No |
| `niroo.duplicate_hire` | `write` | No |
| `niroo.import_candidate` | `write` | No |
| `niroo.mark_ad_posted` | `write` | No |
| `niroo.pause_hire` | `write` | No |
| `niroo.read_board_applicants` | `write` | No |
| `niroo.refresh_shortlist` | `write` | No |
| `niroo.regenerate_ad` | `write` | No |
| `niroo.resume_hire` | `write` | No |
| `niroo.set_my_notifications` | `write` | No |
| `niroo.set_screening_questions` | `write` | No |
| `niroo.set_shortlist_choice` | `write` | No |
| `niroo.stop_collecting` | `write` | No |
| `niroo.suggest_salary` | `write` | No |
| `niroo.undo_action` | `write` | No |
| `niroo.update_ad` | `write` | No |
| `niroo.update_hire` | `write` | No |

## Events

| Direction | Published contract names |
| --- | --- |
| Publishes | `niroo.job.published`, `niroo.hire.started`, `niroo.hire.completed`, `niroo.shortlist.ready`, `niroo.candidate.status_changed` |
| Consumes | `core.approval.decided`, `core.consent.revoked`, `core.contact.unsubscribed`, `core.dsr.requested`, `core.entitlement.changed`, `core.job.published`, `core.user.deleted` |
| Webhooks | — |

Match the event identifier to the receiving record before replaying a delivery. Confirm the connection separately for this installation.

## HTTP operations

| Method | Path | Operation |
| --- | --- | --- |
| `GET` | `/v1/activity` | What Niroo did — the action ledger |
| `POST` | `/v1/activity/{item_id}/undo` | Undo a reversible action within 10 minutes |
| `POST` | `/v1/ai/assist` | An AI read of what a page shows: a summary, next steps, an explanation, a label or a draft |
| `POST` | `/v1/ai/classify` | Sort up to 25 short texts into the given labels, with a reason each |
| `GET` | `/v1/approvals` | Approval cards waiting for you |
| `GET` | `/v1/approvals/{approval_id}` | Get Approval |
| `POST` | `/v1/approvals/{approval_id}/confirm` | Confirm what an assistant prepared for you |
| `POST` | `/v1/approvals/{approval_id}/decision` | Approve, edit-and-approve or reject a card (human only) |
| `POST` | `/v1/billing/checkout` | Payment link for a project, an extension or Plus |
| `GET` | `/v1/billing/plan` | Get Plan |
| `GET` | `/v1/business` | Business profile |
| `PATCH` | `/v1/business` | Edit the business profile |
| `POST` | `/v1/business` | Create a business (the tenant) |
| `GET` | `/v1/business/members` | The owner and their team |
| `POST` | `/v1/business/members` | Invite a teammate with a one-time link |
| `POST` | `/v1/business/members/accept` | Accept a team invitation |
| `POST` | `/v1/business/members/invitation` | Look at an invitation before accepting it |
| `DELETE` | `/v1/business/members/{member_id}` | Remove a teammate (access ends now) |
| `PATCH` | `/v1/business/members/{member_id}` | Change an approver's powers |
| `PUT` | `/v1/business/resana-org` | Link the business to its Resana company (Niroo on the Resana stack) |
| `POST` | `/v1/candidate-questions/{question_id}/answer` | Answer Candidate Question |
| `DELETE` | `/v1/candidates/{candidate_id}` | Delete a candidate (audited) |
| `GET` | `/v1/candidates/{candidate_id}` | Full profile: answers, CV, evidence and timeline |
| `POST` | `/v1/candidates/{candidate_id}/decisions` | advance / reject / hire — reject and hire only with a human token |
| `GET` | `/v1/candidates/{candidate_id}/files/{file_id}` | Short-lived signed link to a file (5 minutes, audited) |
| `POST` | `/v1/candidates/{candidate_id}/messages` | Free message from the owner, labelled “Message from …” |
| `POST` | `/v1/candidates/{candidate_id}/notes` | Private owner note (never reaches the model) |
| `GET` | `/v1/candidates/{candidate_id}/transcript` | Whole conversation including voice transcripts |
| `GET` | `/v1/channels` | The business's own Bale/Telegram channels |
| `POST` | `/v1/channels` | Connect a channel after verifying the bot is an admin |
| `GET` | `/v1/channels/bots` | Bot usernames to add as channel admin |
| `DELETE` | `/v1/channels/{channel_id}` | Disconnect a channel |
| `POST` | `/v1/chat/messages` | Owner web chat turn (same agent as the Bale/Telegram bot) |
| `POST` | `/v1/chat/ticket` | Short-lived ticket for the owner's live chat WebSocket |
| `POST` | `/v1/decisions/{decision_id}/undo` | Undo an advance within 10 minutes |
| `POST` | `/v1/exports` | Project PDF, candidates CSV or a full archive |
| `GET` | `/v1/exports/{export_id}` | Status and a 24-hour link |
| `GET` | `/v1/hires` | Hiring projects: search, filters and order over all of them |
| `POST` | `/v1/hires` | Start a hiring project from a sentence (chat calls the same) |
| `GET` | `/v1/hires/{hire_id}` | Hiring project with counts and next step |
| `PATCH` | `/v1/hires/{hire_id}` | Edit needs (If-Match); changes to the ad need a new approval |
| `GET` | `/v1/hires/{hire_id}/ad` | Ad, fact sheet, channel variants and checks |
| `PUT` | `/v1/hires/{hire_id}/ad` | Edit the ad (new version, needs approval) |
| `POST` | `/v1/hires/{hire_id}/ad/approve` | Approve the ad and questions (publish permission, human only) |
| `POST` | `/v1/hires/{hire_id}/ad/regenerate` | Rewrite with an instruction (“shorter”, “more formal”) |
| `GET` | `/v1/hires/{hire_id}/ad/versions` | Ad Versions |
| `POST` | `/v1/hires/{hire_id}/budgets` | Submit the project's seats and monthly costs for owner review |
| `POST` | `/v1/hires/{hire_id}/cancel` | Cancel Hire |
| `GET` | `/v1/hires/{hire_id}/candidate-questions` | Candidate questions the fact sheet doesn't answer |
| `GET` | `/v1/hires/{hire_id}/candidates` | Candidates with status and summary |
| `POST` | `/v1/hires/{hire_id}/candidates` | Add a walk-in or phone candidate (SMS link goes to an approval card) |
| `GET` | `/v1/hires/{hire_id}/companion` | What the paired browser is doing for this hire's board ads |
| `POST` | `/v1/hires/{hire_id}/duplicate` | Duplicate Hire |
| `GET` | `/v1/hires/{hire_id}/export-to-kadr` | Review a private Kadr draft |
| `POST` | `/v1/hires/{hire_id}/export-to-kadr` | Confirm a reviewed private Kadr draft |
| `POST` | `/v1/hires/{hire_id}/extend` | 30-day extension (paid through billing) |
| `POST` | `/v1/hires/{hire_id}/forwards` | Register a CV or message the owner forwarded |
| `POST` | `/v1/hires/{hire_id}/intake` | Answer the current intake question |
| `POST` | `/v1/hires/{hire_id}/interview-slots/propose` | Propose 3 times per chosen candidate (batch approval card) |
| `GET` | `/v1/hires/{hire_id}/kadr-status` | How the Kadr job of this project is doing |
| `GET` | `/v1/hires/{hire_id}/links` | All tracking links: web, deep links and QR |
| `POST` | `/v1/hires/{hire_id}/pause` | Pause Hire |
| `GET` | `/v1/hires/{hire_id}/poster` | A4 poster with QR (PDF) |
| `GET` | `/v1/hires/{hire_id}/publications` | List Publications |
| `POST` | `/v1/hires/{hire_id}/publications` | Add a channel after the first publish (approval card) |
| `POST` | `/v1/hires/{hire_id}/rejections/confirm` | Owner confirms the final rejection list (human only) |
| `GET` | `/v1/hires/{hire_id}/rejections/preview` | Final rejection list with each message |
| `POST` | `/v1/hires/{hire_id}/resume` | Resume Hire |
| `POST` | `/v1/hires/{hire_id}/salary-suggestion` | Salary range with source, window and sample size |
| `GET` | `/v1/hires/{hire_id}/screening-questions` | Get Questions |
| `PUT` | `/v1/hires/{hire_id}/screening-questions` | Replace screening questions (3–6, re-approval) |
| `GET` | `/v1/hires/{hire_id}/shortlist` | Shortlist with reasons |
| `POST` | `/v1/hires/{hire_id}/shortlist/refresh` | Build or refresh the shortlist now (even before quorum) |
| `POST` | `/v1/hires/{hire_id}/stop-collecting` | Stop new candidates; started conversations continue |
| `GET` | `/v1/hires/{hire_id}/summary` | Funnel, times and channel performance |
| `GET` | `/v1/insights` | How hiring went over the last 30, 90 or 365 days |
| `GET` | `/v1/interviews` | List Interviews |
| `POST` | `/v1/interviews` | Schedule an interview at a fixed time |
| `PATCH` | `/v1/interviews/{interview_id}` | Move or cancel an interview (If-Match) |
| `GET` | `/v1/interviews/{interview_id}/ics` | Interview Ics |
| `POST` | `/v1/interviews/{interview_id}/outcome` | Attended or no-show |
| `GET` | `/v1/me` | Current user and their businesses |
| `POST` | `/v1/me/link-tokens` | One-time deep link to connect Bale or Telegram |
| `GET` | `/v1/memory` | What the agent remembers about this business |
| `DELETE` | `/v1/memory/{item_id}` | Delete Memory |
| `GET` | `/v1/ops/abuse-reports` | Suspicious-ad reports and abuse_detector flags |
| `POST` | `/v1/ops/businesses/{business_id}/reinstate` | Reinstate |
| `POST` | `/v1/ops/businesses/{business_id}/suspend` | Suspend: stop every project and take ads down |
| `GET` | `/v1/ops/fairness/checks` | Latest platform-wide counterfactual fairness checks |
| `POST` | `/v1/ops/fairness/checks` | Run a counterfactual fairness check now |
| `POST` | `/v1/ops/fairness/samples` | Sample shortlists for human review and counterfactual tests |
| `GET` | `/v1/ops/fairness/survey` | Anonymous candidate survey, reported only above the minimum sample |
| `GET` | `/v1/ops/hires/{hire_id}/trace` | Masked agent trace for support (audited) |
| `GET` | `/v1/pool` | Past candidates who agreed to hear about future openings |
| `DELETE` | `/v1/pool/{entry_id}` | Remove Pool Entry |
| `POST` | `/v1/public/apply/{code}` | Start a candidate's web conversation (captcha) |
| `GET` | `/v1/public/candidates/{token}` | Candidate's own status page |
| `POST` | `/v1/public/candidates/{token}/chat-ticket` | Short-lived ticket for the live chat WebSocket |
| `POST` | `/v1/public/candidates/{token}/data-request` | Export or erase my data — sends an SMS code |
| `POST` | `/v1/public/candidates/{token}/data-request/verify` | Verify the SMS code and run the export or erasure |
| `POST` | `/v1/public/candidates/{token}/human-review` | Ask a human to review the decision |
| `GET` | `/v1/public/candidates/{token}/interview` | Time, address or link of the interview |
| `POST` | `/v1/public/candidates/{token}/interview/cancel` | Candidate Cancel |
| `POST` | `/v1/public/candidates/{token}/interview/confirm` | “I'll be there” |
| `GET` | `/v1/public/candidates/{token}/interview/ics` | Candidate Ics |
| `POST` | `/v1/public/candidates/{token}/interview/pick` | Pick one of the proposed times |
| `POST` | `/v1/public/candidates/{token}/interview/reschedule` | Ask for other times (at most twice) |
| `POST` | `/v1/public/candidates/{token}/messages` | Candidate web chat message (HTTP fallback of the WebSocket) |
| `POST` | `/v1/public/candidates/{token}/pool` | Join or leave the business's talent pool (separate consent, 12 months at most) |
| `POST` | `/v1/public/candidates/{token}/unsubscribe` | Stop non-essential messages |
| `POST` | `/v1/public/candidates/{token}/uploads` | Upload a CV or certificate photo (≤10 MB) |
| `POST` | `/v1/public/candidates/{token}/withdraw` | Candidate Withdraw |
| `GET` | `/v1/public/captcha` | Self-hosted proof-of-work challenge |
| `GET` | `/v1/public/jobs/{code}` | Published fact sheet of an ad (no exact address) |
| `GET` | `/v1/public/payments/zarinpal` | Zarinpal return address: verify the payment, grant the credit, back to billing |
| `POST` | `/v1/public/reports` | Report a suspicious ad (captcha) |
| `GET` | `/v1/public/t/{code}` | Count a tracking-link or QR click and redirect |
| `DELETE` | `/v1/publications/{publication_id}` | Remove Publication |
| `POST` | `/v1/publications/{publication_id}/mark-posted` | Record a guided manual post (e.g. the Divar link) |
| `POST` | `/v1/publications/{publication_id}/sync` | Read the board ad's applicants now (the paired browser does it) |
| `GET` | `/v1/settings/autonomy` | Get Autonomy |
| `PUT` | `/v1/settings/autonomy` | Put Autonomy |
| `GET` | `/v1/settings/availability` | Interview hours |
| `PUT` | `/v1/settings/availability` | Set interview hours from text (“Saturday and Sunday, 4 to 7 pm”) or slots |
| `GET` | `/v1/settings/calendar` | Get Calendar |
| `PUT` | `/v1/settings/calendar` | Put Calendar |
| `GET` | `/v1/settings/notifications` | Get Notifications |
| `PATCH` | `/v1/settings/notifications` | Patch Notifications |
| `GET` | `/v1/settings/templates` | Get Templates |
| `PUT` | `/v1/settings/templates` | Put Templates |
| `POST` | `/v1/shortlist-items/{item_id}/choice` | interview / later / no |
| `GET` | `/v1/webhooks` | Webhook subscriptions for niroo.* events (Plus plan) |
| `POST` | `/v1/webhooks` | Subscribe an https address; the signing secret is shown once |
| `DELETE` | `/v1/webhooks/{webhook_id}` | Delete Webhook |
| `GET` | `/v1/webhooks/{webhook_id}/deliveries` | The 50 most recent deliveries |
| `POST` | `/v1/webhooks/{webhook_id}/test` | Send a signed test event now |
| `GET` | `/v1/workforce` | Review staffing coverage, pending budgets or decision history |
| `POST` | `/v1/workforce/{plan_id}/decision` | Owner approves or rejects one unchanged budget |

[Introduction](index.md) · [Features](features.md) · [AI agents](agents.md) · **Interfaces** · [Deployment](deployment.md)
