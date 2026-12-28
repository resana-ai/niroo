# نیرو · رابط‌ها

[معرفی](index.md) · [امکانات](features.md) · [دستیار و عامل‌ها](agents.md) · **رابط‌ها** · [راه‌اندازی](deployment.md) · [English](../en/interfaces.md)

در هسته، پروژه را با نیاز شعبه‌های فوری مقایسه کنید. پیش از فرستادن به کادر، موقعیت مقصد و مجاز بودن انتقال هر متقاضی را بررسی کنید.

<p align="center"><img src="../figures/connections.svg" alt="اتصال و تبادل رویداد" width="496"></p>

برای هر درخواست از نشانی سرویس همان محیط و توکن مختص مخاطب آن استفاده کنید. الگوی مسیر را با شناسهٔ پروندهٔ مجاز پر کنید. روش، پارامترها و پاسخ را در مرجع تعاملی بخوانید.

[مرجع تعاملی](../../../apps/web/public/reference/index.html) · [اتصال‌ها](../../explore.html?lang=fa#connections) · [فیلتر ابزارها](../../explore.html?lang=fa#tools)

## دامنه‌های دسترسی

خط تیره یعنی این ویژگی در شرح عمومی آن دامنه ثبت نشده است. مجوز مؤثر را در نشست جاری بررسی کنید.

| دامنه | کاربرد | دستیار | فقط کارکنان |
| --- | --- | --- | --- |
| `niroo.internal` | — | — | — |
| `niroo.hires:read` | دیدن استخدام‌ها | بله | — |
| `niroo.hires:write` | شروع و تغییر استخدام | بله | — |
| `niroo.candidates:read` | دیدن کاندیدها | بله | — |
| `niroo.candidates:write` | ویرایش کاندیدها | — | — |
| `niroo.decisions:write` | تصمیم درباره‌ی کاندیدها | — | — |
| `niroo.interviews:read` | دیدن مصاحبه‌ها | بله | — |
| `niroo.interviews:write` | برنامه‌ریزی مصاحبه | — | — |
| `niroo.approvals:write` | تأیید کارهای دستیار | — | — |
| `niroo.settings:read` | دیدن تنظیمات | — | — |
| `niroo.settings:write` | تغییر تنظیمات | — | — |
| `niroo.billing:write` | پرداخت هزینه‌ی استخدام | — | — |
| `niroo.exports:write` | خروجی گرفتن | — | — |

## ابزارهای MCP

<p align="center"><img src="../figures/tools.svg" alt="گردش کار و ابزارها" width="496"></p>

ردیف‌ها کلاس هر ابزار را نشان می‌دهند. برای هر تغییر ابتدا سیاست همان ابزار و مراحل تأیید را بخوانید.

| ابزار | نوع | نیاز به فعال‌سازی در مرجع |
| --- | --- | --- |
| `niroo.cancel_hire` | `critical` | خیر |
| `niroo.change_business` | `critical` | خیر |
| `niroo.change_channel` | `critical` | خیر |
| `niroo.change_colleague` | `critical` | خیر |
| `niroo.change_interview` | `critical` | خیر |
| `niroo.change_settings` | `critical` | خیر |
| `niroo.delete_candidate` | `critical` | خیر |
| `niroo.forget` | `critical` | خیر |
| `niroo.invite_colleague` | `critical` | خیر |
| `niroo.invite_to_interviews` | `critical` | خیر |
| `niroo.message_candidate` | `critical` | خیر |
| `niroo.record_decision` | `critical` | خیر |
| `niroo.record_interview_outcome` | `critical` | خیر |
| `niroo.schedule_interview` | `critical` | خیر |
| `niroo.send_rejections` | `critical` | خیر |
| `niroo.undo_decision` | `critical` | خیر |
| `niroo.add_candidate` | `outward` | خیر |
| `niroo.answer_candidate_question` | `outward` | خیر |
| `niroo.publish_ad` | `outward` | خیر |
| `niroo.take_down_ad` | `outward` | خیر |
| `niroo.get_ad` | `read` | خیر |
| `niroo.get_availability` | `read` | خیر |
| `niroo.get_business` | `read` | خیر |
| `niroo.get_candidate` | `read` | خیر |
| `niroo.get_hire` | `read` | خیر |
| `niroo.get_hire_part` | `read` | خیر |
| `niroo.get_hire_summary` | `read` | خیر |
| `niroo.get_insights` | `read` | خیر |
| `niroo.get_my_notifications` | `read` | خیر |
| `niroo.get_plan` | `read` | خیر |
| `niroo.get_settings` | `read` | خیر |
| `niroo.get_shortlist` | `read` | خیر |
| `niroo.list_activity` | `read` | خیر |
| `niroo.list_approvals` | `read` | خیر |
| `niroo.list_candidate_questions` | `read` | خیر |
| `niroo.list_candidates` | `read` | خیر |
| `niroo.list_hires` | `read` | خیر |
| `niroo.list_interviews` | `read` | خیر |
| `niroo.list_talent_pool` | `read` | خیر |
| `niroo.search_records` | `read` | خیر |
| `niroo.add_candidate_note` | `write` | خیر |
| `niroo.ask_niroo` | `write` | خیر |
| `niroo.duplicate_hire` | `write` | خیر |
| `niroo.import_candidate` | `write` | خیر |
| `niroo.mark_ad_posted` | `write` | خیر |
| `niroo.pause_hire` | `write` | خیر |
| `niroo.read_board_applicants` | `write` | خیر |
| `niroo.refresh_shortlist` | `write` | خیر |
| `niroo.regenerate_ad` | `write` | خیر |
| `niroo.resume_hire` | `write` | خیر |
| `niroo.set_my_notifications` | `write` | خیر |
| `niroo.set_screening_questions` | `write` | خیر |
| `niroo.set_shortlist_choice` | `write` | خیر |
| `niroo.stop_collecting` | `write` | خیر |
| `niroo.suggest_salary` | `write` | خیر |
| `niroo.undo_action` | `write` | خیر |
| `niroo.update_ad` | `write` | خیر |
| `niroo.update_hire` | `write` | خیر |

## رویدادها

| مسیر | نام‌های ثبت‌شده |
| --- | --- |
| انتشار | `niroo.job.published`, `niroo.hire.started`, `niroo.hire.completed`, `niroo.shortlist.ready`, `niroo.candidate.status_changed` |
| مصرف | `core.approval.decided`, `core.consent.revoked`, `core.contact.unsubscribed`, `core.dsr.requested`, `core.entitlement.changed`, `core.job.published`, `core.user.deleted` |
| وب‌هوک | — |

پیش از تکرار تحویل، شناسهٔ رویداد و وضعیت مقصد را با هم ببینید. مشخصات یک رویداد به معنای وجود اتصال فعال در محیط شما نیست.

## عملیات HTTP

| روش | مسیر | عنوان در قرارداد |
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

[معرفی](index.md) · [امکانات](features.md) · [دستیار و عامل‌ها](agents.md) · **رابط‌ها** · [راه‌اندازی](deployment.md)
