# NirooDatabaseDown / NirooDatabaseReplicationLag

**Meaning.** The CloudNativePG cluster `niroo-pg` is not answering, or a replica is more than 30 seconds behind the primary.

**Impact.** When the database is down every Niroo service fails readiness and nothing can be saved. Replication lag only puts failover at risk.

## Confirm

```bash
kubectl cnpg status niroo-pg -n niroo
kubectl -n niroo get pods -l cnpg.io/cluster=niroo-pg
kubectl -n niroo logs -l cnpg.io/cluster=niroo-pg --since=15m
```

## Fixes

| Situation | Fix |
| --- | --- |
| Primary failed | CloudNativePG promotes a replica automatically; confirm with `kubectl cnpg status`. Services reconnect through the pooler |
| Storage full | Expand the PVCs (`postgres.storage`) and run `helm upgrade`; check that WAL archiving to `niroo-backups` is working |
| Replica lagging | Check node I/O; `kubectl cnpg restart niroo-pg <replica>` rebuilds it from the primary |
| Data loss or corruption | Restore with point-in-time recovery from the barman backups into a new cluster, then switch the chart to it. RPO is 5 minutes, RTO one hour |

## Notes

Row-level security is enforced for the `niroo` role, so restores must keep table owners and policies; restore as a whole cluster, never with partial table copies.
