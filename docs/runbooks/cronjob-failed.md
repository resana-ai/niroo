# NirooCronJobFailed

**Meaning.** One of Niroo's scheduled jobs failed: `deadline` (closes expired hires), `refund` (returns credits for hires with no completed screening), `usage` (reports usage) or `retention` (deletes data past its retention date), or a migration job.

**Impact.** Depends on the job. `retention` failing is a privacy problem and must be fixed the same day; `refund` failing delays credits to owners.

## Confirm

```bash
kubectl -n niroo get jobs --sort-by=.status.startTime | tail
kubectl -n niroo logs job/<job-name>
```

Each job logs `job.done` with counts when it succeeds.

## Fixes

All jobs are safe to run again:

```bash
kubectl -n niroo create job --from=cronjob/niroo-retention niroo-retention-manual-$(date +%s)
```

For a failed migration, read its logs before re-running; never edit a migration that has run in production, write a new one.
