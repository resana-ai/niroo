# Runbooks

Every Niroo alert links to one of these pages. Each page says what the alert means for owners and candidates, how to confirm it, and how to fix it.

| Alert | Severity | Runbook |
| --- | --- | --- |
| `NirooApiAvailability` | page / ticket | [api-availability.md](api-availability.md) |
| `NirooChatAvailability` | page / ticket | [chat-availability.md](chat-availability.md) |
| `NirooCandidateRepliesSlow` | page / ticket | [candidate-replies-slow.md](candidate-replies-slow.md) |
| `NirooHighLatency` | ticket | [latency.md](latency.md) |
| `NirooConsumerLag` | page | [consumer-lag.md](consumer-lag.md) |
| `NirooDeliveryStalled` | page | [delivery-stalled.md](delivery-stalled.md) |
| `NirooScreeningStalled` | ticket | [screening-stalled.md](screening-stalled.md) |
| `NirooDatabaseDown`, `NirooDatabaseReplicationLag` | page / ticket | [database.md](database.md) |
| `NirooCronJobFailed` | ticket | [cronjob-failed.md](cronjob-failed.md) |
| `NirooFairnessFlips`, `NirooFairnessCheckMissing` | ticket | [fairness.md](fairness.md) |
| `NirooPodRestarting` | ticket | [pod-restarts.md](pod-restarts.md) |

## Everyday tools

```bash
kubectl -n niroo get pods -l app.kubernetes.io/name=niroo
kubectl -n niroo logs deploy/niroo-api --since=30m | jq 'select(.level == "error" or .level == "warning")'
kubectl -n niroo rollout history deploy/niroo-api
kubectl -n niroo rollout undo deploy/niroo-api
```

- Grafana dashboard: **Niroo · overview** (`uid: niroo-overview`).
- Logs are JSON (structlog) with `trace_id`; phone numbers, codes and tokens are scrubbed before they are written.
- Every problem response carries a `trace_id`, so a screenshot from an owner is enough to find the request.

After any `page` incident, write a blameless postmortem in `docs/postmortems/` within five working days.

Not an alert: [backup, restore and rollback](backup-restore-rollback.md).
