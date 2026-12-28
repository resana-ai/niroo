# Workspace search

Resana Core calls `niroo.search_records` from the organization search. A direct MCP client uses the local tool name `search_records` and the same organization and person as the product page. The caller needs `niroo.hires:read`. The tool has read access only.

Search covers project roles, cities, areas and assigned manager names within the selected business. The request takes a query of 2 to 80 characters and an optional limit of 1 to 20. Core requests six results. To retrieve three results through MCP, send this request to the authenticated MCP endpoint.

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search_records","arguments":{"q":"تهران","limit":3}}}
```

The response contains `total`, the count of visible matches, and `items`. Each item has `id`, `kind` (`hire`), `title`, `note`, and an absolute `url` for `/hires/{id}`. Core accepts links only on the configured product origin. Keep the product web origin and Core’s registered public URL in sync. A person following a link must still pass the page’s access checks.

An empty result means no visible records matched. If the product does not answer, check the product’s availability and access settings before interpreting the results. The [tool catalog](agent-actions.md) describes other available actions.

## Assigning a project manager

Open the project as the business owner. Under **Project manager**, choose a person and select **Save assignment**. Only active named owners and delegates with project access appear. The six-character code helps distinguish people who share a name. Choosing **Unassigned** clears the assignment. This label grants no permissions and sends no message.

The dashboard shows the manager beside the role and city. Filter the Copilot or payroll selector by manager, city, role or project ID. Entering a query preserves the selected project until you explicitly choose another one. Check the project code before opening a review. The Copilot link uses the project ID in its fragment. It contains no manager, title or search text.

Removing a member or revoking their project power clears their assignments. Restoring the power requires a fresh assignment. The business owner can reassign work from the project page. Closed projects cannot be reassigned.

## API and rollout

Apply Niroo API migration `0014` first. Existing projects are initially unassigned. A downgrade removes the assignment column. Export any assignments you need to retain before rollback.

Read the current project and `ETag` from `GET /v1/hires/{hire_id}`. To assign a manager, the owner sends `PATCH /v1/hires/{hire_id}` with the current `If-Match` value and the single field `manager_member_id`. Use a business membership identifier from `GET /v1/business/members` or send JSON null to clear. If another owner session changed the project, refresh before retrying. Updating the project and assigning a manager require separate requests.

The project and list APIs return a nullable `manager` containing the membership ID and display name. `GET /v1/hires?q=…`, `list_hires` and `search_records` match the eligible manager across all authorized projects. Neither search tool returns a staff name field. The assistant cannot assign managers.

## Estimating payroll

The payroll planner starts at the project's minimum pay when available. Enter monthly base pay and monthly benefits **per open position in toman**. A single decimal place represents one rial. The estimate multiplies those values by open positions and by one or twelve months. It assumes each position stays filled for the whole period and excludes taxes and other costs. Monthly and annual totals use the same inputs. Changing the project resets the estimate. These local calculations leave job ads and approvals unchanged.

## Applicant lists

In **Projects**, open a project and choose **Candidates**. Search the list, choose a hiring stage and select a match band to narrow the results. Changing a filter restarts the list at page one. **Show more** keeps the filters. **First page** returns to the beginning. An invalid page link returns you to the first matching page and explains what happened.

Use `GET /v1/hires/{hire_id}/candidates` for the product list. The assistant's `list_candidates` tool requires `niroo.candidates:read` and access to the project. Combine `hire_id`, `q` (up to 80 characters), `status`, `band`, `source`, `completed` and `limit` (up to 50). Repeat with the returned `next_cursor` until it is empty. The assistant searches visible display names only. Phone fields and full names hidden by a display name never participate in its matching. Organization-wide `search_records` continues to return projects only.
