# What an assistant can do in Niroo

Written by `python apps/api/scripts/agent_actions.py` from `apps/api/src/niroo_api/mcp`. A test compares it with the API's routes, so a new action needs a tool or a reason.

Classes: `read` looks. `write` changes something inside the business and can be undone. `outward` reaches another person or publishes, and waits for the owner's yes. `critical` changes nothing: the assistant prepares it and the person confirms it on the page it returns.

Tools: 58.

## Tools

| Tool | Class | What it does |
| --- | --- | --- |
| `add_candidate` | outward | Add a person the owner knows to a hire by name and mobile. |
| `add_candidate_note` | write | Add a note about a candidate for the business's own people. |
| `answer_candidate_question` | outward | Draft the employer's answer to a question candidates asked. |
| `ask_niroo` | write | Natural-language command or question to Niroo; creates or updates hiring projects. |
| `cancel_hire` | critical | Cancel a hiring project for good: the ad comes down and waiting interviews are called off. |
| `change_business` | critical | Change the business's profile: name, city, industry, size, address, tone, how long data is kept, and the talent pool. |
| `change_channel` | critical | Connect the business's own Bale or Telegram channel (values.platform and values.handle), or disconnect one. |
| `change_colleague` | critical | Change a colleague's powers (values.powers, from project, publish, message and decide) or remove them. |
| `change_interview` | critical | Move an interview to another time or place, or cancel it. |
| `change_settings` | critical | Change one part of the settings: how much Niroo does on its own, the interview times, the message templates or the calendar. |
| `delete_candidate` | critical | Delete a candidate and everything Niroo keeps about them, for good. |
| `duplicate_hire` | write | Start a new hiring project as a copy of an earlier one. |
| `forget` | critical | Delete one thing Niroo remembers about the business (item_id), or take one person out of the talent pool (entry_id). |
| `get_ad` | read | The current ad of a hiring project: its status, the fact sheet, the text for Resana, wording the fairness check flagged with an alternative, and the public link once it is approved. |
| `get_availability` | read | Read the weekly times when the business can hold interviews. |
| `get_business` | read | The business Niroo hires for: name, city, industry, size, the tone it writes in, the plan and whether the talent pool is on. |
| `get_candidate` | read | Read one candidate: their answers, Niroo's reading with evidence, notes, interviews, questions and timeline. |
| `get_hire` | read | One hiring project in full: the role, what it needs, the schedule and pay it offers, its state, how many people applied and finished the chat, and what happens next. |
| `get_hire_part` | read | Read one part of a hiring project: earlier ad versions, the screening questions, the apply links, where the ad is published, what the paired browser is doing, or whether it moved to Kadr. |
| `get_hire_summary` | read | How one hiring project went: the funnel from visits to hires, each channel's clicks, started and finished chats, and the time to publish, to a shortlist and to a hire. |
| `get_insights` | read | How hiring went over the last 30, 90 or 365 days: projects filled and unfilled, the funnel from applied to hired, where candidates came from, interviews held and missed, and the median time to a shortlist and to a hire. |
| `get_my_notifications` | read | Read where and when Niroo writes to this person. |
| `get_plan` | read | The plan of the business, for its owner: project credits and when they run out, how many projects may run at once and what was used. |
| `get_settings` | read | Read one part of the business's settings: connected channels, how much Niroo does on its own, message templates, the calendar, colleagues, or what Niroo remembers. |
| `get_shortlist` | read | Shortlist of a hiring project with reasons (no phone numbers, files or transcripts). |
| `import_candidate` | write | Bring a person who answered a hire's ad somewhere else (a job board, a messenger) into the hire: candidate is what the page showed (name, mobile, profile link, a note), source is the site and the page address. |
| `invite_colleague` | critical | Invite a colleague as a delegate with named powers, or as a viewer. |
| `invite_to_interviews` | critical | Propose interview times to shortlisted candidates of a hire, from the business's free hours. |
| `list_activity` | read | What Niroo did, newest first: each action with who did it (Niroo, the owner, a colleague) and the approval behind it. |
| `list_approvals` | read | The approval cards waiting for the owner: what Niroo wants to do (publish the ad, send first messages, invite to interviews, send final rejections), for which project and whether this person may decide it. |
| `list_candidate_questions` | read | Questions candidates asked that the ad's fact sheet does not answer, with how many people asked each. |
| `list_candidates` | read | People who applied to a hiring project: display name, status, the band Niroo placed them in, where they came from and whether they finished the chat. |
| `list_hires` | read | Hiring projects with state, counts and the next step. |
| `list_interviews` | read | Interviews of the business or of one hiring project: who, when, the status (proposed, scheduled, confirmed, done, cancelled, no_show) and how often it was moved. |
| `list_talent_pool` | read | Past candidates who agreed to hear about future openings: display name, the role they applied for, the band and until when the consent lasts. |
| `mark_ad_posted` | write | Record that the owner posted the ad on a board by hand, with its address. |
| `message_candidate` | critical | Send a message the owner worded to one candidate. |
| `pause_hire` | write | Pause a hiring project: Niroo stops taking new candidates and sending anything until it is resumed. |
| `publish_ad` | outward | Publish a hire's approved ad on more channels: Resana, the business's own Bale or Telegram channel, or a job board (Divar, Jobinja, e-Estekhdam, Karboom, JobVision, IranTalent), where the browser the business connected to Resana posts it with the business's own account (mode companion; guided_manual only when asked for). |
| `read_board_applicants` | write | Ask the paired browser to read a job board ad's new applicants now. |
| `record_decision` | critical | Record the owner's decision about one candidate: advance to the shortlist, reject, or hire with a start date. |
| `record_interview_outcome` | critical | Record whether the candidate came to the interview, with a note. |
| `refresh_shortlist` | write | Build a hire's shortlist again with everyone who has finished the chat. |
| `regenerate_ad` | write | Rewrite a hire's ad with an instruction, such as shorter or friendlier. |
| `resume_hire` | write | Resume a paused hiring project from where it stopped. |
| `schedule_interview` | critical | Fix an interview with a candidate at an exact time, in person, by phone or by video. |
| `search_records` | read | Search hiring projects visible to this caller. |
| `send_rejections` | critical | Send the final polite answer to the named candidates of a hire. |
| `set_my_notifications` | write | Choose where and when Niroo writes to this person: channel, quiet hours and the daily digest. |
| `set_screening_questions` | write | Replace the questions Niroo asks every candidate of a hire. |
| `set_shortlist_choice` | write | Record interview / later / no on a shortlist item; outward follow-ups still need approval. |
| `stop_collecting` | write | Stop taking new applicants for a hiring project; chats already under way carry on. |
| `suggest_salary` | write | Suggest a fair pay range for a hiring project from similar ads. |
| `take_down_ad` | outward | Take a hire's ad down from one channel or job board. |
| `undo_action` | write | Undo a recent action from the activity list within its ten minutes. |
| `undo_decision` | critical | Take back a decision about a candidate while its message has not been sent. |
| `update_ad` | write | Write a new version of a hire's ad: the fact sheet, or the title and text per channel. |
| `update_hire` | write | Change a hiring project's facts: role, headcount, place, hours, pay, insurance, experience, start, must-haves and nice-to-haves. |

## Actions of the pages

| Address | Tool | Class |
| --- | --- | --- |
| `GET /activity` | `list_activity` | read |
| `POST /activity/{item_id}/undo` | `undo_action` | write |
| `GET /approvals` | `list_approvals` | read |
| `GET /billing/plan` | `get_plan` | read |
| `GET /business` | `get_business` | read |
| `PATCH /business` | `change_business` | critical |
| `GET /business/members` | `get_settings` | read |
| `POST /business/members` | `invite_colleague` | critical |
| `DELETE /business/members/{member_id}` | `change_colleague` | critical |
| `PATCH /business/members/{member_id}` | `change_colleague` | critical |
| `POST /candidate-questions/{question_id}/answer` | `answer_candidate_question` | outward |
| `DELETE /candidates/{candidate_id}` | `delete_candidate` | critical |
| `GET /candidates/{candidate_id}` | `get_candidate` | read |
| `POST /candidates/{candidate_id}/decisions` | `record_decision` | critical |
| `POST /candidates/{candidate_id}/messages` | `message_candidate` | critical |
| `POST /candidates/{candidate_id}/notes` | `add_candidate_note` | write |
| `GET /channels` | `get_settings` | read |
| `POST /channels` | `change_channel` | critical |
| `DELETE /channels/{channel_id}` | `change_channel` | critical |
| `POST /chat/messages` | `ask_niroo` | write |
| `POST /decisions/{decision_id}/undo` | `undo_decision` | critical |
| `GET /hires` | `list_hires` | read |
| `POST /hires` | `ask_niroo` | write |
| `GET /hires/{hire_id}` | `get_hire` | read |
| `PATCH /hires/{hire_id}` | `update_hire` | write |
| `GET /hires/{hire_id}/ad` | `get_ad` | read |
| `PUT /hires/{hire_id}/ad` | `update_ad` | write |
| `POST /hires/{hire_id}/ad/regenerate` | `regenerate_ad` | write |
| `GET /hires/{hire_id}/ad/versions` | `get_hire_part` | read |
| `POST /hires/{hire_id}/cancel` | `cancel_hire` | critical |
| `GET /hires/{hire_id}/candidate-questions` | `list_candidate_questions` | read |
| `GET /hires/{hire_id}/candidates` | `list_candidates` | read |
| `POST /hires/{hire_id}/candidates` | `add_candidate` | outward |
| `GET /hires/{hire_id}/companion` | `get_hire_part` | read |
| `POST /hires/{hire_id}/duplicate` | `duplicate_hire` | write |
| `POST /hires/{hire_id}/forwards` | `import_candidate` | write |
| `POST /hires/{hire_id}/intake` | `ask_niroo` | write |
| `POST /hires/{hire_id}/interview-slots/propose` | `invite_to_interviews` | critical |
| `GET /hires/{hire_id}/kadr-status` | `get_hire_part` | read |
| `GET /hires/{hire_id}/links` | `get_hire_part` | read |
| `POST /hires/{hire_id}/pause` | `pause_hire` | write |
| `GET /hires/{hire_id}/publications` | `get_hire_part` | read |
| `POST /hires/{hire_id}/publications` | `publish_ad` | outward |
| `POST /hires/{hire_id}/rejections/confirm` | `send_rejections` | critical |
| `POST /hires/{hire_id}/resume` | `resume_hire` | write |
| `POST /hires/{hire_id}/salary-suggestion` | `suggest_salary` | write |
| `GET /hires/{hire_id}/screening-questions` | `get_hire_part` | read |
| `PUT /hires/{hire_id}/screening-questions` | `set_screening_questions` | write |
| `GET /hires/{hire_id}/shortlist` | `get_shortlist` | read |
| `POST /hires/{hire_id}/shortlist/refresh` | `refresh_shortlist` | write |
| `POST /hires/{hire_id}/stop-collecting` | `stop_collecting` | write |
| `GET /hires/{hire_id}/summary` | `get_hire_summary` | read |
| `GET /insights` | `get_insights` | read |
| `GET /interviews` | `list_interviews` | read |
| `POST /interviews` | `schedule_interview` | critical |
| `PATCH /interviews/{interview_id}` | `change_interview` | critical |
| `POST /interviews/{interview_id}/outcome` | `record_interview_outcome` | critical |
| `GET /memory` | `get_settings` | read |
| `DELETE /memory/{item_id}` | `forget` | critical |
| `GET /pool` | `list_talent_pool` | read |
| `DELETE /pool/{entry_id}` | `forget` | critical |
| `DELETE /publications/{publication_id}` | `take_down_ad` | outward |
| `POST /publications/{publication_id}/mark-posted` | `mark_ad_posted` | write |
| `POST /publications/{publication_id}/sync` | `read_board_applicants` | write |
| `GET /settings/autonomy` | `get_settings` | read |
| `PUT /settings/autonomy` | `change_settings` | critical |
| `GET /settings/availability` | `get_availability` | read |
| `PUT /settings/availability` | `change_settings` | critical |
| `GET /settings/calendar` | `get_settings` | read |
| `PUT /settings/calendar` | `change_settings` | critical |
| `GET /settings/notifications` | `get_my_notifications` | read |
| `PATCH /settings/notifications` | `set_my_notifications` | write |
| `GET /settings/templates` | `get_settings` | read |
| `PUT /settings/templates` | `change_settings` | critical |
| `POST /shortlist-items/{item_id}/choice` | `set_shortlist_choice` | write |

## Without a tool

| Address | Reason |
| --- | --- |
| `POST /ai/assist` | The page's own wording helper; the assistant words things itself. |
| `POST /ai/classify` | The page's own wording helper; the assistant words things itself. |
| `GET /approvals/{approval_id}` | The card is the owner's own yes; list_approvals gives its address. |
| `POST /approvals/{approval_id}/confirm` | The card is the owner's own yes; list_approvals gives its address. |
| `POST /approvals/{approval_id}/decision` | The card is the owner's own yes; list_approvals gives its address. |
| `POST /billing/checkout` | Paying is the owner's own step on the billing page. |
| `POST /business` | Opening a new business account is the first step after signing in. |
| `POST /business/members/accept` | It belongs to signing in or to the person's own account. |
| `POST /business/members/invitation` | It belongs to signing in or to the person's own account. |
| `PUT /business/resana-org` | It belongs to signing in or to the person's own account. |
| `GET /candidates/{candidate_id}/files/{file_id}` | Raw file bytes: a tool never carries them. |
| `GET /candidates/{candidate_id}/transcript` | The chat is the candidate's own words to Niroo; get_candidate gives the answers and their evidence. |
| `GET /channels/bots` | Names of Niroo's bots, shown while connecting a channel. |
| `POST /chat/ticket` | It belongs to signing in or to the person's own account. |
| `POST /exports` | Raw file bytes: a tool never carries them. |
| `GET /exports/{export_id}` | Raw file bytes: a tool never carries them. |
| `POST /hires/{hire_id}/ad/approve` | The card is the owner's own yes; list_approvals gives its address. |
| `POST /hires/{hire_id}/budgets` | A project planner enters the pay, benefits and cost assumptions in the workspace. |
| `GET /hires/{hire_id}/export-to-kadr` | The review a person reads before moving a hire. |
| `POST /hires/{hire_id}/export-to-kadr` | The person confirms the exact review they read on the hire's page. |
| `POST /hires/{hire_id}/extend` | Paying is the owner's own step on the billing page. |
| `GET /hires/{hire_id}/poster` | Raw file bytes: a tool never carries them. |
| `GET /hires/{hire_id}/rejections/preview` | The confirm page of send_rejections; get_shortlist names the people. |
| `GET /interviews/{interview_id}/ics` | Raw file bytes: a tool never carries them. |
| `GET /me` | It belongs to signing in or to the person's own account. |
| `POST /me/link-tokens` | It belongs to signing in or to the person's own account. |
| `GET /webhooks` | Developer settings with a secret. |
| `POST /webhooks` | Developer settings with a secret. |
| `DELETE /webhooks/{webhook_id}` | Developer settings with a secret. |
| `GET /webhooks/{webhook_id}/deliveries` | Developer settings with a secret. |
| `POST /webhooks/{webhook_id}/test` | Developer settings with a secret. |
| `GET /workforce` | Use get_insights with staffing=true for counts. Wages and the named roster stay in the signed-in workspace. |
| `POST /workforce/{plan_id}/decision` | The business owner confirms the exact staffing budget on the review page. |
