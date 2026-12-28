# Workforce planning

Use **Workforce planning** in the main menu, or open the command menu with Ctrl+K or ⌘K and search for the page. Persian users can search for **برنامه‌ریزی نیرو**. On a phone, use the search button in the page header. Press Escape to return to the opening control.

## From project to budget

1. Open **New budget**. Search for an open project by name, city, manager or ID. Check the selected project after a search. Its current seat target applies to the proposal.
2. Specify the branch, shift and effective date. The branch is a named allocation, such as the name of an office. A project has one effective branch and shift at a time. Use separate projects when the same job has multiple allocations.
3. Enter monthly salary and benefits per person in toman, including zero benefits if appropriate. Persian and English digits are supported. One decimal place represents one rial. Describe the working hours and included costs.
4. Review **Monthly** and **Annual**, then choose **Request approval**. The dashboard estimate covers remaining vacancies. A formal budget covers every planned seat. A project can have one pending budget at a time.
5. The owner can open **Approvals** and choose **Review staffing budgets**. Check the requester's name, seat target, salary, benefits and assumptions. Add a decision note, choose **Approve** or **Reject** and confirm. A changed role, seat count or closed project blocks approval. Reject the stale request and start again for an open project.

Every amount is stored in whole Iranian rials (IRR). A salary of 17,300,000.1 toman and benefits of 792,106.2 toman for four seats mean 72,368,425.2 toman per month or 868,421,102.4 per year. Annual totals cover twelve months. Taxes and other costs are excluded. Approval records a plan without changing an ad, initiating payment or contacting a candidate.

## Investigate a shortfall

Use **Staffing** to filter by branch, shift and date. Select **Apply**. The numbers cover every matching page. Open a project's **Approved seats** button to read its budget and **Active hires** to see the linked candidate records. Each button works with Tab, Enter, Space or touch.

An approval applies from the later of its effective date and the date of approval in the business time zone. The latest applicable effective date wins. The latest approval wins for the same date. A transfer to another branch removes that project from the old branch's count on the transfer date. Cancelled projects are excluded.

An active hire is a currently hired candidate with a hiring decision that has not been undone and a start date on or before the selected date. If there is no recorded start date, the decision date applies. This reports current hiring records against the selected date. It cannot reconstruct a historical employee roster, departures or absences. A project's excess hires never cancel another project's shortfall.

## Access and integrations

Enable the application database migration through Alembic revision 0015 before serving the new routes. New records use the same tenant isolation as other Niroo business tables. No existing headcount is automatically approved.

The API requires an authenticated business member with the project permission or owner role. Supply the business in `X-Resana-Org`. Only a human can access individual workforce records and change a budget. The owner may submit a proposal and must take a separate action to approve it.

| Operation | Required permission and behavior |
|---|---|
| `GET /v1/workforce` | `niroo.hires:read` and `niroo.candidates:read`. Use `mode=coverage`, `pending` or `history`. Optional filters include `hire_id`, `branch`, `shift`, `as_of` (ISO date for coverage) and `page` (one-based, 20 plans). |
| `POST /v1/hires/{hire_id}/budgets` | `niroo.hires:write`. Supply the current project ETag in `If-Match`. The server derives the seat count and approver. |
| `POST /v1/workforce/{plan_id}/decision` | `niroo.hires:write` and the business owner role. Send a decision of `approve` or `reject`, optionally with a note. A conflicting final decision returns 409. |
| MCP `get_insights` | Ask for `staffing=true` and optionally specify `branch`, `shift` or `as_of`. Staffing requires the same project and read permissions. Its summary contains the date, approved seats, active hires and shortfall. Names and compensation stay out of this result. |

A request body for the next planning period can look like this.

```json
{
  "branch": "Vanak",
  "shift": "night",
  "effective_from": "2027-01-01",
  "salary_rial": 173000001,
  "benefits_rial": 7921062,
  "assumptions": "Includes meals. Overtime is excluded."
}
```

Choose a date on or after today. Use one of `morning`, `afternoon`, `evening`, `night`, `rotating` and `full_day`. For a 412, reload the project and review the current target. For a 409, inspect pending budgets and history before retrying. A 403 requires a check of membership, scopes and project access.
