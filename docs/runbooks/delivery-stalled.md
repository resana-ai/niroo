# NirooDeliveryStalled

**Meaning.** The agent handled more than 20 conversation turns in the last hour but no outbound message (invites, reminders, results, owner cards) was delivered.

**Impact.** Candidates and owners stop hearing from Niroo: interview invitations and reminders do not arrive.

## Confirm

```bash
kubectl -n niroo logs deploy/niroo-agent --since=1h | jq 'select(.event | test("delivery\\.|scheduler\\."))'
kubectl -n niroo logs deploy/niroo-chat --since=1h | jq 'select(.event | test("channel\\.send"))'
```

Pending messages are in the `outbound_messages` table:

```sql
select status, count(*) from niroo_api.outbound_messages group by status;
```

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| Chat unavailable | `delivery.chat_unavailable` | Follow [chat-availability.md](chat-availability.md) |
| Scheduler not running | No `scheduler.*` logs | Check `NIROO_AGENT_RUN_SCHEDULER` and that at least one agent pod holds the sweep lock in Valkey (`agent:sweeps`) |
| Quiet hours | It is between 21:00 and 08:00 Tehran time | Expected: candidate messages wait for the morning |
| Messenger rejects messages | `channel.send_rejected` | Check bot tokens and that candidates have not blocked the bot |
