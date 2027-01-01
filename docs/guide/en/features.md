# Niroo · Features

[Introduction](index.md) · **Features** · [AI agents](agents.md) · [Interfaces](interfaces.md) · [Deployment](deployment.md) · [فارسی](../fa/features.md)

A café needs a morning supervisor in three weeks. Enter the hours and headcount, compare the project budget with the available allowance, then review the advertisement before choosing a channel.

<p align="center"><img src="../figures/features.svg" alt="First task, feature index and AI assistant" width="496"></p>

| Guide | Before you start |
| --- | --- |
| [Review a project with Copilot](features.md#topic-project-review) | On Home, open Hire Copilot. Your business must be linked to a Resana organization. A project review also requires an active hire. |
| [Describe a new hire](features.md#topic-new-hire) | Choose New hire after creating a business. The owner or a delegate with Start hires permission can begin. A hire credit may be required. |
| [Find a hiring project](features.md#topic-hires-list) | Open Hires for your business to browse its hiring projects, including closed ones. Home shows today’s work plan. |
| [Plan today’s hiring work](features.md#topic-work-plan) | Open Home with access to an active project. The work plan uses the projects currently loaded on the dashboard. |
| [Estimate monthly hiring costs](features.md#topic-vacancy-budget) | On Home, open Hiring budget and choose a project. Search by role, city, manager or project ID. |
| [Inspect shift coverage](features.md#topic-staffing) | Open Workforce planning as the business owner or a delegate with Project permission. You can use Ctrl+K or ⌘K to find it. |
| [Submit or decide a staffing budget](features.md#topic-budget-approvals) | Choose New budget in Workforce planning. Select an open project, branch, shift and effective date. One project can have one pending budget at a time. |
| [Rewrite and publish an ad](features.md#topic-ad-versions) | In Hires, open a project and select Ad after the intake conversation. Publishing requires the owner or a delegate with Publish permission. |
| [Connect a messaging channel](features.md#topic-channel-setup) | As the owner, open Settings and choose Your channels. You need a configured Bale or Telegram bot and permission to manage a public channel. |
| [Control automatic actions and approvals](features.md#topic-approval-controls) | The owner configures Settings, then Autonomy. Owners and delegates with the relevant power can decide on waiting cards in Approvals. |
| [Build and compare a shortlist](features.md#topic-shortlist) | In Hires, open an active project and choose Shortlist. You need screened candidates and permission to make shortlist decisions. |
| [Propose interview times](features.md#topic-interview-times) | The owner sets weekly hours under Settings, Interview hours. Return to Shortlist with messaging permission and at least one person marked Interview. |
| [Record a hiring decision](features.md#topic-candidate-decisions) | In Hires, choose a project, open Candidates and select a person. Final decisions require a signed-in person with decision authority. |
| [Create a private Kadr draft](features.md#topic-kadr-export) | As the business owner, open a hire with vacancies in Hires. Both products must be connected and installed in the same Resana organization. You need Kadr draft access. |
| [Invite teammates and delegate work](features.md#topic-team-permissions) | As the owner, open Settings, then Team. View-only seats are available on all plans. Approver seats require Niroo Plus. |
| [Choose a single project or Plus](features.md#topic-project-credits) | Open Billing and check open projects, banked credits and the end of the current term. A first free project lasts 30 days. A purchased project lasts 60 days. |

![Niroo](../../images/workspace.png)

Niroo keeps versions of the job ad, its budget and pending actions. A publication request can be waiting for a decision even after the assistant has finished.

<a id="topic-project-review"></a>

## Review a project with Copilot

<p align="center"><img src="../figures/guide-project-review.svg" alt="Review a project with Copilot" width="496"></p>

On Home, open Hire Copilot. Your business must be linked to a Resana organization. A project review also requires an active hire.

### Steps

1. Choose Review a hiring project and select its role.
2. Open Preview in Copilot, verify the organization and start the review in Resana.
3. For a business-wide view, choose Hiring activity and a date range.

### Worked example

Shirin runs two cashier projects in Isfahan. She chooses the evening project for the Jolfa branch and opens its Copilot preview.

Confirm the business before starting. Compare the returned applicant count with the Jolfa project, keeping the morning project separate.

### Check the result

The project review reads the selected hire’s summary. Hiring activity works before your first project. Opening a preview sends no message to candidates.

> **Field note**
>
> Two branches may use the same role name. Confirm the branch in the project before opening Copilot and compare the returned summary with that project.

### Related API operations and tools

- [`GET /v1/hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires)
- [`GET /v1/hires/{hire_id}/summary`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fsummary)
- [`niroo.list_hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.list_hires)
- [`niroo.get_hire_summary`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_hire_summary)

[Interactive chapter](../../explore.html?lang=en#guide/project-review) · [All features](features.md)

<a id="topic-new-hire"></a>

## Describe a new hire

<p align="center"><img src="../figures/guide-new-hire.svg" alt="Describe a new hire" width="496"></p>

Choose New hire after creating a business. The owner or a delegate with Start hires permission can begin. A hire credit may be required.

### Steps

1. Describe the role, shift and location in one sentence, such as two cashiers for mornings in Shiraz.
2. Answer the remaining questions about hours, pay and headcount.
3. Check What I understood and choose Review the ad.

### Worked example

A Rasht bakery needs two packers from 6 am to noon. The owner enters both openings in one project, answers the pay question and reviews the summary.

The summary should say Rasht, two people and a six-hour shift. If it says one person, correct the brief before reviewing the ad.

### Check the result

Niroo saves a project you can reopen in Hires. When a credit is required, check Billing before continuing. Reviewing the ad lets you inspect it before publishing.

> **Field note**
>
> If you need two people on different shifts, give each shift its own hours. Recheck the total headcount in the summary before reviewing the ad.

### Related API operations and tools

- [`POST /v1/hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fhires)
- [`POST /v1/hires/{hire_id}/intake`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fintake)
- [`GET /v1/hires/{hire_id}`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D)
- [`niroo.get_hire`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_hire)

[Interactive chapter](../../explore.html?lang=en#guide/new-hire) · [All features](features.md)

<a id="topic-hires-list"></a>

## Find a hiring project

<p align="center"><img src="../figures/guide-hires-list.svg" alt="Find a hiring project" width="496"></p>

Open Hires for your business to browse its hiring projects, including closed ones. Home shows today’s work plan.

### Steps

1. Choose Active, Closed or All.
2. Search by role, place or manager, then narrow the list by city, hiring stage or capacity.
3. Select Waiting for approval to see projects with a pending decision.

### Worked example

Juniper Coffee has three active projects. Roya sets City to Seattle to find the pastry chef opening. The cafe supervisor is also based in Seattle and the barista role is in Portland.

The list should show two projects. Roya opens Pastry Chef and checks that the project heading shows Seattle before reviewing the ad.

### Check the result

Each card shows the project’s stage, candidate counts and next step. Check the location and open the card to continue with that project.

> **Field note**
>
> Clear all resets the filters within the current view. If an earlier project is still missing from Active, switch to Closed or All.

### Related API operations and tools

- [`GET /v1/hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires)
- [`GET /v1/hires/{hire_id}`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D)
- [`niroo.list_hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.list_hires)
- [`niroo.get_hire`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_hire)

[Interactive chapter](../../explore.html?lang=en#guide/hires-list) · [All features](features.md)

<a id="topic-work-plan"></a>

## Plan today’s hiring work

<p align="center"><img src="../figures/guide-work-plan.svg" alt="Plan today’s hiring work" width="496"></p>

Open Home with access to an active project. The work plan uses the projects currently loaded on the dashboard.

### Steps

1. Select the priority view to find pending approvals, shortlists, decisions and projects ending within 72 hours.
2. Follow a row to the relevant screen.
3. Mark it reviewed or copy the action counts for a teammate.

### Worked example

Neda’s dashboard includes a kitchen project ending in 48 hours and a cashier ad awaiting approval. She filters her work plan to Priority.

Open the cashier request. Marking its row reviewed only tracks Neda’s reading on this page. A pending approval still needs a decision.

### Check the result

Review marks are local to the page. Restore or reload clears them. The copied summary contains action names and totals without project or applicant details.

> **Field note**
>
> An item marked reviewed can return after a reload. Open the linked decision and check its state before assuming a teammate needs to act again.

### Related API operations and tools

- [`GET /v1/hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires)
- [`GET /v1/approvals`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fapprovals)
- [`niroo.list_hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.list_hires)
- [`niroo.list_approvals`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.list_approvals)

[Interactive chapter](../../explore.html?lang=en#guide/work-plan) · [All features](features.md)

<a id="topic-vacancy-budget"></a>

## Estimate monthly hiring costs

<p align="center"><img src="../figures/guide-vacancy-budget.svg" alt="Estimate monthly hiring costs" width="496"></p>

On Home, open Hiring budget and choose a project. Search by role, city, manager or project ID.

### Steps

1. Enter monthly pay and benefits per person in toman.
2. You can enter Persian or English digits and one decimal place.
3. Change between Monthly and Annual to check the totals for unfilled seats.

### Worked example

A café still needs two baristas. For each person, Arash enters monthly pay of 24 million toman and benefits of 3 million toman.

Two unfilled seats should total 54 million toman a month or 648 million a year. Changing the period leaves the per-person amounts intact.

### Check the result

The estimate stays on this page. Check market pay uses available salary data. To submit a budget for every seat, open Plan all seats for this project and verify all amounts there.

> **Field note**
>
> For two remaining seats, enter the pay for one person. Multiplying it yourself would double the estimate a second time.

### Related API operations and tools

- [`GET /v1/hires/{hire_id}`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D)
- [`niroo.get_hire`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_hire)

[Interactive chapter](../../explore.html?lang=en#guide/vacancy-budget) · [All features](features.md)

<a id="topic-staffing"></a>

## Inspect shift coverage

<p align="center"><img src="../figures/guide-staffing.svg" alt="Inspect shift coverage" width="496"></p>

Open Workforce planning as the business owner or a delegate with Project permission. You can use Ctrl+K or ⌘K to find it.

### Steps

1. Select the branch, shift and date, then Apply.
2. Choose Approved seats to read the budget and Active hires to open each person's record.
3. Use Tab and Enter to reach both controls.
4. Reset clears all filters.

### Worked example

A new cashier starts at the Karaj branch on Tuesday. Maryam compares Monday and Tuesday with the same branch and morning shift selected.

With no other change, Tuesday has one more active hire. The approved seat count stays the same. Check the recorded start if both days match.

### Check the result

Each project contributes its most recent effective approval once. Current hires count from their start date, or the decision date if no start date was supplied. The assistant can read aggregate counts with get_insights and staffing=true. It receives no pay or named roster in that summary.

> **Field note**
>
> If a confirmed hire is missing on Monday, compare their start date with the selected date. Clear the shift filter to check whether they belong to a different shift.

### Related API operations and tools

- [`GET /v1/workforce`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fworkforce)
- [`niroo.get_insights`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_insights)

[Interactive chapter](../../explore.html?lang=en#guide/staffing) · [All features](features.md)

<a id="topic-budget-approvals"></a>

## Submit or decide a staffing budget

<p align="center"><img src="../figures/guide-budget-approvals.svg" alt="Submit or decide a staffing budget" width="496"></p>

Choose New budget in Workforce planning. Select an open project, branch, shift and effective date. One project can have one pending budget at a time.

### Steps

1. Enter monthly pay and benefits per person in toman.
2. Record what the costs include.
3. Review all seats and the named approver, then Request approval.
4. Each toman is ten rials.
5. Annual totals use twelve months without adding taxes.

### Worked example

The warehouse lead requests three night-shift seats at 28 million toman in monthly pay and 2 million in benefits per person. One seat is already filled.

The owner should review 90 million toman a month for all three seats. A 60 million estimate covers just the two vacancies.

### Check the result

Only the owner can approve or reject. Open Approvals and Review staffing budgets. Check the amounts, add an optional note and confirm the decision. History keeps the decision. Rejected proposals leave existing coverage unchanged. If the role or target changed, reject and request a fresh budget.

> **Field note**
>
> An estimate for unfilled seats can differ from a budget covering the whole project. Compare headcounts and monthly units before requesting a correction.

### Related API operations and tools

- [`POST /v1/hires/{hire_id}/budgets`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fbudgets)
- [`GET /v1/workforce`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fworkforce)
- [`POST /v1/workforce/{plan_id}/decision`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fworkforce%2F%7Bplan_id%7D%2Fdecision)

[Interactive chapter](../../explore.html?lang=en#guide/budget-approvals) · [All features](features.md)

<a id="topic-ad-versions"></a>

## Rewrite and publish an ad

<p align="center"><img src="../figures/guide-ad-versions.svg" alt="Rewrite and publish an ad" width="496"></p>

In Hires, open a project and select Ad after the intake conversation. Publishing requires the owner or a delegate with Publish permission.

### Steps

1. Check the confirmed pay, work hours, location and screening questions.
2. Select a channel version and request a specific rewrite such as Make it shorter.
3. Review the new version and any warnings before choosing Approve and publish.

### Worked example

The short channel version of a driver ad omits the required Saturday shift. Before publication, Pouya restores Saturday and compares the revised copy with the original.

Check that the selected version names Saturday and keeps the agreed pay. Approval can queue distribution, so leave it pending until both details match.

### Check the result

Rewriting creates a new version. Approval queues publication. Check each channel’s status on Overview and open the public job page when available.

> **Field note**
>
> After shortening an ad for a channel, compare its hours, location and pay with the approved brief. Restore any essential condition that disappeared.

### Related API operations and tools

- [`GET /v1/hires/{hire_id}/ad/versions`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fad%2Fversions)
- [`PUT /v1/hires/{hire_id}/ad`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=put+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fad)
- [`niroo.get_ad`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_ad)
- [`niroo.update_ad`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=write+niroo.update_ad)

[Interactive chapter](../../explore.html?lang=en#guide/ad-versions) · [All features](features.md)

<a id="topic-channel-setup"></a>

## Connect a messaging channel

<p align="center"><img src="../figures/guide-channel-setup.svg" alt="Connect a messaging channel" width="496"></p>

As the owner, open Settings and choose Your channels. You need a configured Bale or Telegram bot and permission to manage a public channel.

### Steps

1. Add the bot shown for your messenger as an administrator with posting permission.
2. Select the messenger, enter the channel handle beginning with @ and provide a display name.
3. Choose Connect.

### Worked example

The store owner enters the public handle for her Bale channel, but the displayed Niroo bot can only read posts. Connection verification fails.

Verify the handle and the bot’s posting permission in that channel. After connecting, confirm it appears under Your channels before deciding which ad to approve.

### Check the result

Check that the bot is listed as an admin. If verification fails, correct the handle or bot permissions. Connecting a channel is separate from approving an ad for publication.

> **Field note**
>
> A channel’s display name may differ from its public handle. Copy the handle from the channel you administer and confirm the matching bot has permission to post.

### Related API operations and tools

- [`GET /v1/channels`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fchannels)
- [`POST /v1/channels`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fchannels)
- [`niroo.change_channel`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=critical+niroo.change_channel)

[Interactive chapter](../../explore.html?lang=en#guide/channel-setup) · [All features](features.md)

<a id="topic-approval-controls"></a>

## Control automatic actions and approvals

<p align="center"><img src="../figures/guide-approval-controls.svg" alt="Control automatic actions and approvals" width="496"></p>

The owner configures Settings, then Autonomy. Owners and delegates with the relevant power can decide on waiting cards in Approvals.

### Steps

1. Choose Observe, Suggest, With your approval or Autonomous within limits.
2. For automatic actions, pick eligible messages or invitations and set daily caps and quiet hours.
3. In Approvals, open Details and approve or reject a waiting request.

### Worked example

Farid uses With your approval for interview invitations. Two receptionists are on the invitation list, and a request is waiting in Approvals.

Read the recipients in Details. If one has already withdrawn, reject this request and correct the list before considering a new invitation.

### Check the result

Only the last mode enables automatic actions within those limits. Publishing and final hiring decisions still require a person. Check History for expired, replaced or completed requests.

> **Field note**
>
> If invitations have stopped, check the action mode, daily cap and quiet hours before resubmitting. An existing request may still need a person’s decision.

### Related API operations and tools

- [`GET /v1/settings/autonomy`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fsettings%2Fautonomy)
- [`GET /v1/approvals/{approval_id}`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fapprovals%2F%7Bapproval_id%7D)
- [`POST /v1/approvals/{approval_id}/decision`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fapprovals%2F%7Bapproval_id%7D%2Fdecision)
- [`niroo.get_settings`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_settings)
- [`niroo.list_approvals`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.list_approvals)

[Interactive chapter](../../explore.html?lang=en#guide/approval-controls) · [All features](features.md)

<a id="topic-shortlist"></a>

## Build and compare a shortlist

<p align="center"><img src="../figures/guide-shortlist.svg" alt="Build and compare a shortlist" width="496"></p>

In Hires, open an active project and choose Shortlist. You need screened candidates and permission to make shortlist decisions.

### Steps

1. If the list is pending, check the screened count and use Build it now when offered.
2. Compare the top two or three profiles and inspect the evidence for each criterion.
3. Mark each person Interview, Later or No.

### Worked example

For a stock clerk opening, Roya compares how two people counted returns. Hamed describes a daily reconciliation. Behzad’s answer is missing.

Roya marks Hamed for interview and Behzad for later review. Only Hamed belongs on the proposed invitation list from this pair.

### Check the result

Interview adds the person to the proposed invitation list. Review the recipients separately before sending result messages. Closed projects keep their shortlist for reference.

> **Field note**
>
> Compare evidence under the same criterion for each person. Where an answer is missing, add a follow-up question to your interview notes.

### Related API operations and tools

- [`GET /v1/hires/{hire_id}/shortlist`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fshortlist)
- [`POST /v1/shortlist-items/{item_id}/choice`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fshortlist-items%2F%7Bitem_id%7D%2Fchoice)
- [`niroo.get_shortlist`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_shortlist)
- [`niroo.set_shortlist_choice`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=write+niroo.set_shortlist_choice)

[Interactive chapter](../../explore.html?lang=en#guide/shortlist) · [All features](features.md)

<a id="topic-interview-times"></a>

## Propose interview times

<p align="center"><img src="../figures/guide-interview-times.svg" alt="Propose interview times" width="496"></p>

The owner sets weekly hours under Settings, Interview hours. Return to Shortlist with messaging permission and at least one person marked Interview.

### Steps

1. Add available days, start and end times, interview length and gaps.
2. In the shortlist planner, choose phone, in person or video.
3. Supply the location or meeting URL as needed and choose Propose times.

### Worked example

The branch manager has only 30 minutes free on Monday morning. Each phone interview takes 30 minutes and the weekly plan requires a 10-minute gap.

Widen the window to an hour before proposing a time. Check Approvals and Interviews to distinguish a waiting proposal from a booked conversation.

### Check the result

Depending on the autonomy settings, this can send invitations or create an approval request. Check Approvals and then the project’s Interviews tab. If there are no suitable times, update the weekly plan.

> **Field note**
>
> A free half-hour cannot fit a thirty-minute conversation plus a gap. Widen the window before sending another proposal.

### Related API operations and tools

- [`GET /v1/settings/availability`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fsettings%2Favailability)
- [`PUT /v1/settings/availability`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=put+%2Fv1%2Fsettings%2Favailability)
- [`POST /v1/hires/{hire_id}/interview-slots/propose`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Finterview-slots%2Fpropose)
- [`niroo.get_availability`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_availability)
- [`niroo.list_interviews`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.list_interviews)

[Interactive chapter](../../explore.html?lang=en#guide/interview-times) · [All features](features.md)

<a id="topic-candidate-decisions"></a>

## Record a hiring decision

<p align="center"><img src="../figures/guide-candidate-decisions.svg" alt="Record a hiring decision" width="496"></p>

In Hires, choose a project, open Candidates and select a person. Final decisions require a signed-in person with decision authority.

### Steps

1. Read the screening answers, assessment and interview history.
2. For a screened person, choose Move to shortlist to advance them.
3. To confirm a hire, check the name, add an optional start date and private note, then confirm.

### Worked example

The café has two open seats. After reviewing Pari’s interview, the owner confirms her hire with a start date next Saturday.

One vacancy should remain. Check next Saturday in Workforce planning to see when Pari starts counting as active.

### Check the result

A hire changes the filled count and may trigger a candidate message. The person who advanced a candidate can undo that move within ten minutes. Check Activity for other actions still eligible for Undo.

> **Field note**
>
> Check the filled count after confirming a hire. When the start is in the future, compare staffing on that date as well as today.

### Related API operations and tools

- [`GET /v1/candidates/{candidate_id}`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fcandidates%2F%7Bcandidate_id%7D)
- [`POST /v1/candidates/{candidate_id}/decisions`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fcandidates%2F%7Bcandidate_id%7D%2Fdecisions)
- [`GET /v1/workforce`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fworkforce)
- [`niroo.get_candidate`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_candidate)

[Interactive chapter](../../explore.html?lang=en#guide/candidate-decisions) · [All features](features.md)

<a id="topic-kadr-export"></a>

## Create a private Kadr draft

<p align="center"><img src="../figures/guide-kadr-export.svg" alt="Create a private Kadr draft" width="496"></p>

As the business owner, open a hire with vacancies in Hires. Both products must be connected and installed in the same Resana organization. You need Kadr draft access.

### Steps

1. Choose Review Kadr draft.
2. Check the organization, role, city, open positions and schedule, which defaults to full-time when unspecified.
3. Confirm Create private draft and follow Open in Kadr.

### Worked example

Two of four service-desk seats are still open in Yazd. The owner reviews the Kadr draft for the connected organization and checks the work schedule.

The private job should have two openings. Reopening the handoff should lead to the same draft with its edits intact and no copied applicants.

### Check the result

If the project changed, review again. Retrying opens the existing job without overwriting edits. Niroo keeps its project. No applicants, compensation, notes, messages or publication are included.

> **Field note**
>
> The private draft starts with role details. Check the schedule and enter compensation in Kadr before submitting the draft for review.

### Related API operations and tools

- [`GET /v1/hires/{hire_id}/export-to-kadr`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fexport-to-kadr)
- [`POST /v1/hires/{hire_id}/export-to-kadr`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fexport-to-kadr)
- [`GET /v1/hires/{hire_id}/kadr-status`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires%2F%7Bhire_id%7D%2Fkadr-status)

[Interactive chapter](../../explore.html?lang=en#guide/kadr-export) · [All features](features.md)

<a id="topic-team-permissions"></a>

## Invite teammates and delegate work

<p align="center"><img src="../figures/guide-team-permissions.svg" alt="Invite teammates and delegate work" width="496"></p>

As the owner, open Settings, then Team. View-only seats are available on all plans. Approver seats require Niroo Plus.

### Steps

1. Choose Invite a teammate and enter the person’s name.
2. Select View only or Approver and grant only the needed powers, such as starting hires, publishing or messaging.
3. Create the invite link and share it privately.

### Worked example

The owner asks Tara to monitor a bakery project without messaging candidates or publishing ads. Tara joins through a private, one-use View only invitation.

Team should list Tara as a viewer. If she later needs approval powers, review the Plus requirement and grant only the needed powers.

### Check the result

The link works once. Viewers can inspect projects without changing them. Return to Team to adjust a delegate’s powers or remove access.

> **Field note**
>
> A one-use invitation can be opened by the first recipient. If the intended person cannot join, check current members and remove any unintended access before issuing a fresh link.

### Related API operations and tools

- [`POST /v1/business/members/invitation`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=post+%2Fv1%2Fbusiness%2Fmembers%2Finvitation)
- [`GET /v1/business/members`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fbusiness%2Fmembers)
- [`niroo.invite_colleague`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=critical+niroo.invite_colleague)
- [`niroo.get_business`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_business)

[Interactive chapter](../../explore.html?lang=en#guide/team-permissions) · [All features](features.md)

<a id="topic-project-credits"></a>

## Choose a single project or Plus

<p align="center"><img src="../figures/guide-project-credits.svg" alt="Choose a single project or Plus" width="496"></p>

Open Billing and check open projects, banked credits and the end of the current term. A first free project lasts 30 days. A purchased project lasts 60 days.

### Steps

1. Use one project credit for a single hire, or Plus for up to three concurrent projects over a 30-day term.
2. One-off credits remain available while Plus covers the active projects.
3. A separate 30-day extension continues a chosen active project and retains consumption.

### Worked example

Cypress Café has three active Plus projects and one banked project purchase. A fourth manager wants to start hiring today.

The banked credit stays unused while Plus covers three projects. Wait for a place to open or review the balance after the term ends. Expiry creates no extra trial.

### Check the result

Check the project end date and remaining screening, text and transcription allowances. When Plus expires it creates no extra credits. A remaining trial is available only with no open project and after previously purchased credits are used.

> **Field note**
>
> If an active free project was upgraded, inspect that project’s dates and usage before looking for another unused credit.

### Related API operations and tools

- [`GET /v1/billing/plan`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fbilling%2Fplan)
- [`GET /v1/hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=api&item=get+%2Fv1%2Fhires)
- [`niroo.get_plan`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.get_plan)
- [`niroo.list_hires`](../../../apps/web/public/reference/index.html?lang=en&product=niroo&section=tools&item=read+niroo.list_hires)

[Interactive chapter](../../explore.html?lang=en#guide/project-credits) · [All features](features.md)

[Introduction](index.md) · **Features** · [AI agents](agents.md) · [Interfaces](interfaces.md) · [Deployment](deployment.md)
