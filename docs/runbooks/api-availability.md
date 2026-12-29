# NirooApiAvailability

**Meaning.** More than 0.1% of requests to `niroo-api` are failing with a 5xx status over the SLO window, and the error budget is burning faster than allowed.

**Impact.** Owners cannot load hires, approve cards or record decisions; job pages and candidate chats on the web fail; the bots cannot act for owners.

## Confirm

1. Open **Niroo · overview** and look at *Server error ratio* and *Requests per second* for `niroo-api`.
2. Find the failing routes:
   ```promql
   sum by (http_route) (rate(http_server_request_duration_seconds_count{service="niroo-api",http_response_status_code=~"5.."}[5m]))
   ```
3. Read the errors:
   ```bash
   kubectl -n niroo logs deploy/niroo-api --since=15m | jq 'select(.level == "error")'
   ```

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| A bad release | Errors started right after a rollout | `kubectl -n niroo rollout undo deploy/niroo-api`, then open an incident on the release |
| Database unavailable | `readyz` fails, `asyncpg` connection errors | Follow [database.md](database.md) |
| Pool exhausted | `TimeoutError` acquiring connections, high latency first | Scale the API (`kubectl -n niroo scale deploy/niroo-api --replicas=6`) and check the pooler (`kubectl -n niroo get pooler`) |
| Identity unreachable | 401/503 on every authenticated route, JWKS fetch errors | Check `niroo-identity` pods and its own logs |
| Migration not applied | `UndefinedColumn` or `UndefinedTable` errors | Re-run the migration hook: `helm upgrade` the same release, or `kubectl -n niroo create job --from=...` from the last `niroo-api-migrate-*` job |

## Afterwards

Check that no approval card was executed twice: every decision is idempotent, but look for `approval.relay_failed` warnings and re-send stuck cards from **Approvals** if needed.
