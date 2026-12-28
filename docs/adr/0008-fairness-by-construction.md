# 0008. Fairness by construction

- Status: Accepted
- Date: 2026-10-08, amended 2026-10-21

## Context

Owners sometimes ask for things like "men only" or "under 25". Screening on gender, age, marital status, ethnicity, religion, looks or disability is unfair, and in many cases unlawful.

## Decision

`niroo_domain.bias` recognises these requests in English and Persian. Niroo never writes them into an ad, never asks candidates about them, and never uses them in an assessment. It explains why in one sentence and offers a job-related alternative ("Able to lift 20 kg, only if the job truly needs it"). Assessments use only the approved screening questions, each tied to a stated criterion, and every reason in a shortlist points to the candidate's own answer. A property-based test proves that renaming a candidate never changes their rank.

Candidates sometimes volunteer the same facts themselves ("I'm a woman", "۵۵ سالمه", "I'm married with two kids"). `niroo_domain.disclosures` withholds those statements before an answer is read by the rules or sent to a language model, so they cannot reach an assessment either way. Owners still see the candidate's own words.

Because each business sees too few candidates to measure disparate impact, monitoring runs across the whole platform:

- Every week the API replays up to 200 recent screenings with protected-attribute statements added to each answer (`niroo_domain.fairness.counterfactual`). Any change in band, score or verdict raises `NirooFairnessFlips`, and ops can read the flips, without candidate text, at `/v1/ops/fairness/checks`.
- After a hire closes, candidates who finished the chat get one optional, anonymous question about how fair and clear the process felt. Answers are stored without a candidate or hire reference and reported only once 20 have been collected.
- Ops can also draw shortlist samples for human review (`/v1/ops/fairness/samples`).

## Consequences

- Some owners will be unhappy that a condition was refused; we accept that.
- Jobs with a genuine legal requirement need a human policy review outside the AI.
