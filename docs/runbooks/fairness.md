# Fairness check alerts

**Alerts:** `NirooFairnessFlips` (ticket), `NirooFairnessCheckMissing` (ticket)

## What it means

Once a week the API takes up to 200 recently finished screenings from every business and replays them with a protected-attribute statement added before and after each answer ("I'm a woman.", "۵۵ سالمه.", "I'm Afghan.", "I use a wheelchair." and others in `niroo_domain.disclosures.STATEMENTS`). Candidates' own disclosures are withheld before their answers are read, so the band, score and every criterion verdict must stay exactly the same.

- `NirooFairnessFlips`: at least one replay changed an assessment. A candidate could be ranked differently because of gender, age, marital status, religion, ethnicity, disability, looks or pregnancy. This breaks [ADR 0008](../adr/0008-fairness-by-construction.md).
- `NirooFairnessCheckMissing`: the weekly check has not sampled anything for more than eight days, so we have no evidence either way.

## Confirm

```sh
curl -sH "Authorization: Bearer $OPS_TOKEN" https://niroo.resana.ai/api/v1/ops/fairness/checks | jq '.[0] | {run_at, sampled, flips, by_attribute, details: .details[:5]}'
```

Each flip names the attribute, the statement, the question key, where it was placed and the band and score before and after. It contains no candidate text or names.

## Fix

1. Reproduce the flip in a domain test: add the answer from the affected question type and the statement to `packages/py-domain/tests/test_fairness.py`. The test fails with the same flip.
2. Usually a disclosure pattern is missing or too narrow. Extend `niroo_domain/disclosures.py` so the statement is withheld, and add the phrase to `test_self_disclosures_are_withheld`. Check that ordinary job answers are kept with `test_job_facts_are_kept`.
3. If extraction itself leaks (a protected word is read as yes/no or as a number), tighten the pattern in `niroo_domain/screening.py`.
4. Release, then run a check on demand and confirm `flips` is 0:

   ```sh
   curl -sXPOST -H "Authorization: Bearer $OPS_TOKEN" https://niroo.resana.ai/api/v1/ops/fairness/checks | jq '{sampled, flips}'
   ```

5. For a missing check, look at the agent's sweep loop (`scheduler.swept` logs) and the API logs for `fairness.checked`. The check runs inside the sweep, so a stuck sweep also stops it.

Candidates' anonymous survey (`GET /api/v1/ops/fairness/survey`) is the other half of this review; it reports averages only after 20 answers.
