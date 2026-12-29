# NirooHighLatency

**Meaning.** A Niroo service has had p95 request latency above the configured threshold (2 seconds by default) for 15 minutes.

**Impact.** Pages load slowly, approval cards take longer to act, and the bots feel sluggish.

## Confirm

```promql
histogram_quantile(0.95, sum by (le, http_route) (rate(http_server_request_duration_seconds_bucket{service="<service>"}[10m])))
```

Look for one slow route rather than a slow service. Traces (OpenTelemetry, `service.namespace=niroo`) show which call inside the request is slow.

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| Slow queries | Long database spans | Check `pg_stat_statements` on the primary (`kubectl cnpg psql niroo-pg -n niroo`), add the missing index in a new migration |
| Pooler saturated | Waiting clients in PgBouncer stats | Increase `postgres.pooler.instances` or `default_pool_size` |
| Upstream slow | Long spans to OpenRouter, Kavenegar, Zarinpal or speech | These calls have timeouts and fallbacks; see [candidate-replies-slow.md](candidate-replies-slow.md) for models |
| CPU throttling | Throttling in container metrics | Raise the component's CPU request or let the HPA scale further |
