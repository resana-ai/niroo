# NirooScreeningStalled

**Meaning.** Candidates have sent more than 50 bot messages in 6 hours, but no screening conversation completed.

**Impact.** Owners get no shortlist; candidates may be stuck in a loop.

## Confirm

1. Pick a recent candidate conversation and read it from the owner's candidate page or the API (`GET /v1/candidates/{id}`), looking at where answers stop being accepted.
2. Check the screener:
   ```bash
   kubectl -n niroo logs deploy/niroo-agent --since=6h | jq 'select(.event | test("screener|turn"))'
   ```

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| A question nobody can answer | The same question repeats with a follow-up | Check the job's screening questions; the owner can edit them, or fix the parser in `niroo_domain.screening` with a test |
| Model output rejected | Model extractions dropped as not confident | Switch to `ai.mode=rules` temporarily; rule-based extraction handles English and Persian |
| Assessment failing | Errors after the last answer | Look for exceptions in `niroo-api` around `screening_completed` |
