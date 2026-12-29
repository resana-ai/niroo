# NirooChatAvailability

**Meaning.** `niroo-chat` is returning 5xx for more than 0.1% of requests: bot webhooks, the candidate web chat (WebSocket and long-poll) or chat tickets.

**Impact.** Telegram and Bale messages from owners and candidates are not processed, and the web chat stops updating. Telegram and Bale retry webhooks for a while, so messages are delayed rather than lost at first.

## Confirm

```promql
sum by (http_route, http_response_status_code) (rate(http_server_request_duration_seconds_count{service="niroo-chat",http_response_status_code=~"5.."}[5m]))
```

```bash
kubectl -n niroo logs deploy/niroo-chat --since=15m | jq 'select(.event | test("bots\\.|chat\\.|channel\\."))'
```

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| Valkey unreachable | Connection errors to `valkey-primary` | Check the platform Valkey; chat keeps no state of its own, so it recovers when Valkey is back |
| Agent down | `chat.agent_error` warnings, 502 from `/internal/v1/turns` | Check `niroo-agent` pods; chat answers owners with a "try again in a few minutes" message meanwhile |
| Bot token revoked | `bots.webhook_failed` or `channel.send_rejected` with 401 | Rotate the token in Vault (`products/niroo`, keys `NIROO_CHAT_TELEGRAM_TOKEN` / `NIROO_CHAT_BALE_TOKEN`, and `NIROO_IDENTITY_TELEGRAM_BOT_TOKEN` with the same Telegram value so Mini App sign-in keeps working); External Secrets refreshes within an hour, or restart the deployment |
| Messenger API blocked or slow | `channel.send_unreachable` | Bale and the web chat stay available; tell owners in the status page if Telegram is blocked |

## Afterwards

Webhook updates are de-duplicated by `update_id`, so replays from Telegram or Bale are safe.
