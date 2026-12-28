# 0001. Record architecture decisions

- Status: Accepted
- Date: 2026-10-08

## Context

Niroo is six services, a web app, a shared domain package and a deployment. Decisions about boundaries, data and AI behaviour are expensive to reverse and easy to forget, and new contributors need to know why the code looks the way it does.

## Decision

We keep short decision records in `docs/adr/NNNN-title.md`. Each has a status, a date, the context, the decision and its consequences. Major dependency upgrades also get a record.

## Consequences

- Reviews of large changes start from the record, not from the diff.
- Records are part of the repository and change through pull requests like code.
