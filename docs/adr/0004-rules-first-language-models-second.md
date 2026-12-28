# 0004. Rules first, language models second

- Status: Accepted
- Date: 2026-10-08

## Context

Owners describe hires in loose sentences and voice notes; candidates answer in a few words. Language models understand this well but are slow, sometimes unavailable, and can invent facts. Free models on OpenRouter come and go and have rate limits.

## Decision

Everything Niroo must get right is done by deterministic rules in `niroo_domain`, which has no I/O and over 95% test coverage: intake parsing, salary suggestions, fact sheets, ad text, screening questions, answer extraction, assessments, bias and fraud checks, scheduling and messages. Language models add understanding on top:

- every model call has a versioned prompt and a JSON schema; output that does not conform is discarded,
- extracted values are only used when the model says it is confident and the value passes the same validation as rule output,
- model-written ads must keep every number, link and anti-fraud line from the facts, or they are rejected,
- free models are chosen by ranking the live OpenRouter catalogue, with fallback to the next model and finally to rules.

`ai.mode` can be `auto`, `rules`, `claude` or `openrouter`.

## Consequences

- Niroo keeps working, with plainer wording, when every model is down.
- A nightly workflow runs every AI feature against free models to catch prompt regressions.
- Rules need care for new phrasings in English and Persian; they are covered by property-based and example tests.
