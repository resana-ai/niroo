# 0009. English as the product language

- Status: Accepted
- Date: 2026-10-16
- Supersedes: the earlier Persian-first, bilingual interface

## Context

Niroo was first built Persian-first with an English option. The product owner decided that every part of the product should be English.

## Decision

All output is English: the web app (single locale, left to right), bot and chat replies, ads, screening questions, assessments, activity logs, approval summaries, SMS texts, posters, reports, problem details and model prompts. Niroo still **understands** Persian input: owners and candidates can write or speak in Persian, Persian digits are accepted, and the rule parsers keep their Persian vocabulary alongside English. Dates are shown in the Gregorian calendar in Tehran time (for example "Saturday, 10 October at 16:30") and amounts as "15M toman".

## Consequences

- One set of copy to maintain and test; end-to-end tests assert that no Persian text appears in pages or bot replies.
- Persian names typed by people still render correctly through font fallbacks.
- The Persian interface can be brought back later as a translation, without changing the domain rules.
