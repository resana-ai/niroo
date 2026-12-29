# NirooConsumerLag

**Meaning.** A Niroo Kafka consumer group (`niroo-api`, `niroo-agent` or `niroo-sourcing`) is more than 500 events behind for 10 minutes.

**Impact.** Things that happen after events are delayed: publishing to channels after an approval, shortlist building, closing ads when a hire completes, and data-subject requests.

## Confirm

```bash
kubectl -n kafka exec -it <broker-pod> -- rpk group describe niroo-agent
kubectl -n niroo logs deploy/niroo-agent --since=15m | jq 'select(.event == "consumer.reconnect" or .level == "error")'
```

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| Consumers crashed or restarting | Pod restarts, `consumer.reconnect` warnings | Fix the crash (see [pod-restarts.md](pod-restarts.md)); consumers resume from their committed offsets |
| A poison event | The same offset fails again and again | Find the event in logs by `trace_id`, fix the handler, deploy; handlers are idempotent so replays are safe |
| A traffic spike | Lag falls on its own | Scale the consumer's deployment; partitions limit useful replicas to 3 per topic |

## Afterwards

The API writes every event to its outbox first, so nothing is lost while consumers catch up. Watch `outbox.relay_failed` warnings in `niroo-api` to make sure events are leaving the outbox too.

## Set aside

An event, answer or audit entry that the receiver refuses for good (Core answers 403, 404 or 422, or it is too large for Kafka) is set aside so that the others go on. It keeps its content and a mark in the column `refused` of `niroo_api.outbox`. While Core or Kafka is away nothing is set aside: the rows wait and are sent in order when it is back.

| Mark | What it is | State | Alert |
| --- | --- | --- | --- |
| `entry` | anything else | closed until you send it again | `NirooOutboxRefused` (ticket) |
| `deletion` | about the deletion or export of a person's data | a request, or our answer to it, stays open and is tried again every minute; an audit entry waits for you | `NirooDeletionOpen` (page) |

`NirooOutboxWaiting` (page) rings when a row without a mark waits too long, `NirooOutboxMeasureMissing` (ticket) when nobody measures. The API reads the numbers from the database (`niroo_outbox_refused`, `niroo_outbox_oldest_waiting_seconds`), so they survive a restart.

Find the rows:

```sql
SELECT id, topic, key, refused, created_at, published_at IS NULL AS open
FROM niroo_api.outbox WHERE refused IS NOT NULL ORDER BY created_at;
```

The reason is in the log of the time, under the id of the row. Remove the cause first (the company removed the product, a scope is missing, a fault in our code). Then send the row again:

```sql
UPDATE niroo_api.outbox SET refused = NULL, published_at = NULL WHERE id = '...';
```

If it is refused again, the mark comes back. Never delete a row with the mark `deletion`: the person's request is not finished. If the company no longer exists in Core, write that down with the ticket and clear the mark.

The topic `incoming` holds events of Core that Niroo's API could not handle five times. An event that the agent or the sourcing service could not handle goes to `<topic>.dlq`, and the API keeps it here under its own topic; sent again, it goes back to that service. If such a row is about a deletion, its mark stays, and rings, until you have seen in the service's log that it is done and clear the mark yourself (`UPDATE niroo_api.outbox SET refused = NULL WHERE id = 'in_...' AND published_at IS NOT NULL;`).

Before you go back to the version without the mark, finish the open rows: the step back closes the rows only this version can work on, and keeps them.
