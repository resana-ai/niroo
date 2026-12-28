# Architecture decision records

Short records of the decisions that shape Niroo. Each one says what we decided, why, and what it costs. A superseded decision stays in place with a link to the one that replaced it.

| # | Decision | Status |
| --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-run-standalone-with-real-integrations.md) | Run standalone with real integrations instead of a mocked platform | Accepted |
| [0003](0003-tenant-isolation-with-row-level-security.md) | Isolate businesses with Postgres row-level security | Accepted |
| [0004](0004-rules-first-language-models-second.md) | Rules first, language models second | Accepted |
| [0005](0005-a-human-approves-every-outward-action.md) | A human approves every outward action | Accepted |
| [0006](0006-transactional-outbox-and-cloudevents.md) | Transactional outbox and CloudEvents on Kafka | Accepted |
| [0007](0007-own-oidc-identity-with-phone-and-messenger-sign-in.md) | Our own OIDC identity with phone and messenger sign-in | Accepted |
| [0008](0008-fairness-by-construction.md) | Fairness by construction | Accepted |
| [0009](0009-english-as-the-product-language.md) | English as the product language | Accepted |
| [0010](0010-signed-webhooks-with-minimal-payloads.md) | Signed webhooks with minimal payloads | Accepted |
| [0011](0011-talent-pool-with-separate-consent.md) | A talent pool with its own consent, and always-on roles | Accepted |
| [0012](0012-telegram-mini-app-sign-in.md) | Opening Niroo inside Telegram as a Mini App | Accepted |
| [0013](0013-resana-hire-stack.md) | Niroo joins the Resana Hire Stack (Tier B) | Accepted |

New records copy the shape of [0001](0001-record-architecture-decisions.md) and take the next number.
