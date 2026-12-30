# Developing Niroo

[Product overview](README.md) · [Installation](docs/guide/en/deployment.md) · [API and tool inventory](docs/guide/en/interfaces.md)

## About Niroo

Niroo is an AI recruiter for businesses that are too small to have an HR team: a café, a shop, a clinic, a workshop. The owner describes the hire in one sentence, in a chat on the web, Telegram or Bale. Niroo asks for what is missing, suggests fair pay from similar ads, writes the ad, talks to every candidate, turns their answers into a ranked shortlist with the reasons shown, and books the interviews. Nothing is published, sent or declined until the owner approves it, and the product keeps working on its rules alone when no language model is available.

| | |
| --- | --- |
| **Who uses it** | Owners and managers of small businesses, the few colleagues they invite to look or to approve, and candidates, who answer a short screening chat on a phone. |
| **Where it fits** | Niroo is hiring without an HR team in the Resana Hire Stack. A hire can continue in Pazira as an onboarding draft, and on the stack every model call goes through the shared AI gateway with its budgets and cache. |
| **On its own** | Niroo has its own phone sign-in and identity service and needs none of the other products. |
| **Built with** | Python 3.14 and FastAPI, Next.js 16 and React 19, PostgreSQL, Kafka-compatible events, and Helm charts for Kubernetes. The interface is in English. |

## What it does

[Workforce planning](docs/workforce.md) connects a project's approved seats and monthly budget to current hiring decisions. Managers can inspect a branch or shift on a specific date and follow each count to the budget or candidate records. Owners decide budget requests. Copilot can retrieve counts using `get_insights`.

Most small businesses hire without an HR team: the owner writes a rushed ad, gets dozens of calls at all hours, loses CVs in personal chats and hires whoever called last. Niroo does that work for them in a chat on the web, Telegram or Bale, typed or as a voice note, while the owner stays the one who decides.

### 1. Intake

"I need an experienced barista for the evening shift in Shiraz, Zand Street." Niroo understands the role, city and shift from that sentence and asks only for what is missing: days and hours, pay, minimum experience, area.

### 2. Fair pay

It suggests a range from similar recent ads in the same city and says how many ads it is based on. When there is not enough data it says so and asks the owner.

### 3. Ad

One draft per channel, checked against anti-fraud and anti-discrimination rules. Requirements about gender, age, marital status, ethnicity, religion, looks or disability are refused with an explanation.

### 4. Approval and publishing

Nothing goes out until the owner presses Approve. The public job page, apply links, QR code and messenger deep links are created; channels that cannot be posted to automatically get a ready-to-paste text and a tracked link.

### 5. Screening chat

Every candidate is told they are talking to an AI assistant and that a person decides, gives consent, and answers five or six short questions. Questions about the job are answered only from the approved fact sheet; anything else goes to the owner.

### 6. Shortlist with reasons

Answers become an evidence-based assessment ("3 years as a barista, free on the shift days, under 15 minutes away"). The shortlist ranks people only on job-related evidence and shows the reasons for every rank.

### 7. Interviews

Niroo proposes times from the owner's free hours, sends invites after approval, reminds both sides the day before and handles rescheduling.

### 8. Outcome

"I hired Sara." Niroo records the hire and drafts a kind message for everyone else; the owner reviews the list before any rejection is sent.

### 9. Inside the messenger

On Telegram, approval and shortlist cards open Niroo as a Mini App; owners sign in with their phone once and are signed in from the bot after that ([ADR 0012](docs/adr/0012-telegram-mini-app-sign-in.md)).

### 10. A small team

The owner can invite up to five colleagues who can only look: they follow hires, shortlists, assessments and interviews but never see phone numbers, files or transcripts and cannot change anything. On Plus, up to three approvers act on approval cards with the powers the owner picks. Invite links work once, for seven days.

### 11. Insights

One page shows how hiring is going across every role over 30 days, 90 days or 12 months: applications over time, the path from application to hire, the share of strong candidates, which channels bring them, time to shortlist and interview show-up. The home page keeps the last 30 days at a glance.

### 12. Next time

With the talent pool on, people who were turned down can choose, separately, to hear about the next opening for up to 12 months; when the owner hires for the same role again, Niroo suggests inviting them first and waits for approval. On Plus, a role the business always needs can stay open, with a fresh shortlist each month ([ADR 0011](docs/adr/0011-talent-pool-with-separate-consent.md)).

### AI on every page

Beyond the chat, the pages themselves have an AI side. Home opens with Niroo's read of the owner's hiring (where it stands and what to do next, in counts only), and the Insights page explains its own numbers on request; a suggested next step goes straight to Ask Niroo. Both run on Niroo's own `/v1/ai/assist`, rules first: every number in an answer must be on the page, and without a model the page shows a plain summary and says so.

Every language-model feature runs rules first and a model second: deterministic rules in [`niroo_domain`](packages/py-domain/src/niroo_domain) handle the common cases and validate whatever a model returns. Models come from OpenRouter's free tier, picked at runtime from the live catalog, and the product keeps working on rules alone when no model is available ([ADR 0004](docs/adr/0004-rules-first-language-models-second.md)).

The application demo is recorded by [Playwright](apps/web/e2e/demo.spec.ts). Use `make docs` to refresh the demo and the [engineering diagrams](docs/diagrams/render.py).

## Architecture

| Component | What it owns |
| --- | --- |
| [`apps/web`](apps/web) | Next.js 16 app for owners and candidates; the session lives in an encrypted cookie and tokens never reach browser JavaScript |
| [`apps/identity`](apps/identity) | OIDC provider: phone sign-in with one-time codes, Telegram and Bale sign-in, RS256 keys in Postgres, JWKS |
| [`apps/api`](apps/api) | Hires, ads, candidates, shortlists, interviews, approvals, billing, public pages, the MCP server and the transactional outbox |
| [`apps/agent`](apps/agent) | The owner's assistant and the candidate screener; consumes events, runs sweeps, reminders and quiet hours |
| [`apps/chat`](apps/chat) | Web chat streams, Telegram and Bale bots, SMS through Kavenegar, voice notes through Whisper |
| [`apps/sourcing`](apps/sourcing) | CV and document parsing, file storage on S3, publishing to channels |
| [`packages/py-domain`](packages/py-domain) | Pure business rules with no I/O: intake, pay, scheduling, screening, assessment, fairness and fraud checks |
| [`packages/py-common`](packages/py-common) | Settings, security, problem details, events, telemetry and the language-model client shared by the services |

Services never import each other: they call each other over HTTP with service tokens and exchange CloudEvents through a transactional outbox on Kafka ([ADR 0006](docs/adr/0006-transactional-outbox-and-cloudevents.md)). Every tenant table has forced row-level security, so one business can never read another's candidates ([ADR 0003](docs/adr/0003-tenant-isolation-with-row-level-security.md)). Import rules are enforced by `lint-imports`.

```mermaid
stateDiagram-v2
  [*] --> intake
  intake --> salary: role, place and hours known
  salary --> ad_draft: pay agreed
  ad_draft --> awaiting_publish_approval: draft ready
  awaiting_publish_approval --> ad_draft: owner asks for changes
  awaiting_publish_approval --> published: owner approves
  published --> collecting
  collecting --> screening
  collecting --> shortlist_ready
  screening --> shortlist_ready: enough candidates screened
  shortlist_ready --> interviewing: owner picks interviews
  shortlist_ready --> deciding
  interviewing --> deciding: interviews done
  deciding --> interviewing: another round
  deciding --> completed: hire recorded
  collecting --> paused: owner pauses or 72 hours without a reply
  paused --> collecting: owner resumes
  completed --> [*]
  cancelled --> [*]
```

Any running project can also be paused, cancelled or completed; [`niroo_domain.states`](packages/py-domain/src/niroo_domain/states.py) holds the full table.

## Quick start

You need Docker with Compose 2.24 or newer and `make`.

```sh
test -f .env || cp .env.example .env
make up
```

Open <http://localhost:8080>, sign in with any Iranian mobile number (in development the one-time code is shown on the screen) and start a hire. The first start builds the images and takes a few minutes; later starts take seconds.

| URL | What |
| --- | --- |
| <http://localhost:8080> | Owner app and public job pages |
| <http://localhost:8080/api/docs> | Swagger UI ([ReDoc](http://localhost:8080/api/redoc)) |
| <http://localhost:8080/identity/.well-known/openid-configuration> | OIDC discovery |
| <http://localhost:8080/api/mcp> | MCP server for assistants |

`make dev` runs the same stack in the foreground and rebuilds services as you edit them. `make down` stops it.

`make up` runs on the deterministic rules alone. To add language models, put an [OpenRouter](https://openrouter.ai) key in `.env` as `OPENROUTER_API_KEY` and start with `make up NIROO_AI_MODE=openrouter`; only free models are ever called, and a call that would be billed switches the client off. Voice notes need the optional Whisper server: set `NIROO_SPEECH_URL=http://speech:8000` in `.env` and run `docker compose --profile voice up -d`. Telegram and Bale bots start when their tokens are set, and SMS goes out through Kavenegar when its key is set; without them sign-in codes stay on screen and candidates use the web chat.

### AI in the production Compose deployment

[`compose.production.yaml`](compose.production.yaml) can start without `OPENROUTER_API_KEY`. Ordinary hiring flows keep their built-in rules. The dedicated `/v1/ai/assist` and `/v1/ai/classify` endpoints return HTTP 503 with `NIROO_AI_UNAVAILABLE` when the provider is disabled or a fresh request yields no validated answer. A disabled provider cannot serve previously cached model output.

To enable generation, supply the key as a runtime secret and recreate `niroo-api`, `niroo-agent` and `niroo-sourcing`. Chat forwards requests to the agent and receives no model key. The client checks the free model catalog and requests [OpenRouter routing limits](https://openrouter.ai/docs/guides/routing/provider-selection) that deny provider data collection and cap prompt, completion and request prices at zero. These limits can leave no eligible provider. The client masks email addresses and recognized mobile numbers. Review any remaining personal data in the input before enabling external inference.

## Resana Hire Stack

Niroo also runs as one of six products on a shared platform — Keycloak SSO,
Resana Core, LiteLLM, Redpanda, Valkey, MinIO, Qdrant and PostgreSQL — described in
[`ecosystem/`](ecosystem/README.md) (identical in all six repositories). Niroo is a Tier B product: it keeps its own phone sign-in and identity service and sends every model call through the stack's LiteLLM (OpenAI-compatible; `OPENROUTER_URL` points at it), with the stack's model aliases, cache and budgets.

```bash
cd ecosystem && cp .env.example .env && bin/resana-hire join niroo ..       # this checkout, on the running stack
```

On Kubernetes: `ecosystem/helm/resana-hire` for the platform, then `compose/products/niroo.join.yaml`. Standalone mode
(the quick start above) is unchanged. Decision: [ADR 0013](docs/adr/0013-resana-hire-stack.md).

### Resana Copilot

On the stack, the copilot's model calls go through the same LiteLLM gateway, aliases and budgets as Niroo's own AI recruiter. Every screen has a command menu behind ⌘K / Ctrl+K, with a field in the sidebar that opens it: it jumps to any page, and on the stack (`RESANA_COPILOT_URL`, set by the stack's compose overlay and `values-ecosystem.yaml`) it also hands a question to Resana Copilot with this product's context. Standalone installs keep the page jump and never mention the copilot. See [Resana Copilot](ecosystem/README.md#resana-copilot--one-ai-agent-across-the-products).

## Configuration

The Compose stack reads `.env` ([`.env.example`](.env.example) lists every key):

| Variable | Purpose |
| --- | --- |
| `NIROO_ENV` | `dev` or `production`; production refuses development secrets |
| `NIROO_PUBLIC_URL`, `NIROO_HTTP_PORT`, `NIROO_SITE_ADDRESS` | Where the gateway listens and the address used in links and QR codes |
| `NIROO_SECURE_COOKIES` | Send cookies only over HTTPS; turn on behind TLS |
| `NIROO_DEV_CODES` | Show sign-in codes on screen instead of sending SMS; development only |
| `NIROO_AI_MODE` | `auto`, `rules`, `openrouter` or `claude` |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODELS` | OpenRouter key and an optional allow-list of free model ids; empty picks free models from the live catalog |
| `ANTHROPIC_API_KEY` | Key for `claude` mode |
| `NIROO_POSTGRES_PASSWORD`, `NIROO_DB_PASSWORD` | Postgres superuser and the non-superuser role the services connect as |
| `NIROO_SERVICE_SECRET`, `NIROO_WEB_CLIENT_SECRET`, `NIROO_WEB_SESSION_SECRET` | OAuth client secrets and the web session encryption key |
| `NIROO_PHONE_PEPPER`, `NIROO_LINK_SECRET`, `NIROO_CAPTCHA_SECRET`, `NIROO_CHAT_TICKET_SECRET`, `NIROO_WEBHOOK_SECRET` | Phone hashing, candidate links, proof-of-work captcha, chat tickets and the messenger webhook path |
| `NIROO_S3_ACCESS_KEY`, `NIROO_S3_SECRET_KEY` | File storage credentials |
| `NIROO_BOT_MODE`, `NIROO_TELEGRAM_BOT`, `NIROO_BALE_BOT`, `TELEGRAM_BOT_TOKEN`, `BALE_BOT_TOKEN` | Messenger bots: `polling`, `webhook` or `off`, their usernames and tokens; the Telegram token also signs owners in from the Mini App |
| `NIROO_MINI_APP_TOKEN` | Overrides the token the identity service uses to check Mini App launches; `make e2e` and CI set a test value so the journey can sign its own launch data |
| `KAVENEGAR_API_KEY`, `KAVENEGAR_SENDER`, `KAVENEGAR_OTP_TEMPLATE` | SMS for sign-in codes and reminders |
| `ZARINPAL_MERCHANT_ID`, `ZARINPAL_SANDBOX` | Payments for hire credits |
| `NIROO_SPEECH_URL`, `NIROO_SPEECH_MODEL` | Whisper server for voice notes |
| `NIROO_BUILD_CA_BUNDLE` | Extra CA certificates baked into images when building behind a proxy |

### Every setting

The services read their own settings; this list is generated from the `Settings` classes by [`docs/settings_table.py`](docs/settings_table.py) and a test fails when it is out of date.

Every service reads the shared settings below with its own prefix (`NIROO_API_`, `NIROO_AGENT_`, `NIROO_CHAT_`, `NIROO_SOURCING_`, `NIROO_IDENTITY_`); the model keys are read without a prefix.

<details>
<summary>Shared by every service (shown with the <code>NIROO_API_</code> prefix)</summary>

| Variable | Type | Default |
| --- | --- | --- |
| `NIROO_API_ENV` | str | `dev` |
| `NIROO_API_SERVICE_NAME` | str | `niroo` |
| `NIROO_API_PUBLIC_URL` | str | `http://localhost:8080` |
| `NIROO_API_OIDC_ISSUER` | str | `http://localhost:8091` |
| `NIROO_API_OIDC_JWKS_URL` | str | `http://localhost:8091/.well-known/jwks.json` |
| `NIROO_API_OIDC_AUDIENCE` | str | `niroo` |
| `NIROO_API_PLATFORM_API_URL` | str | `http://localhost:8090/platform/v1` |
| `NIROO_API_OAUTH_ENDPOINT` | str | `http://localhost:8091/oauth/token` |
| `NIROO_API_CLIENT_ID` | str | `niroo` |
| `NIROO_API_CLIENT_SECRET` | secret | dev-only value |
| `NIROO_API_PLATFORM_TOKEN_URL` | str, optional | not set |
| `NIROO_API_PLATFORM_CLIENT_ID` | str, optional | not set |
| `NIROO_API_PLATFORM_CLIENT_SECRET` | secret, optional | not set |
| `NIROO_API_KAFKA_BOOTSTRAP` | str | empty |
| `NIROO_API_REDIS_URL` | str | `redis://localhost:6379/0` |
| `NIROO_API_OTEL_ENDPOINT` | str, optional | not set |
| `NIROO_API_LOG_LEVEL` | str | `INFO` |
| `NIROO_API_INTERNAL_AUDIENCE` | str | `niroo-internal` |
| `NIROO_API_API_INTERNAL_URL` | str | `http://localhost:8001` |
| `NIROO_API_AGENT_INTERNAL_URL` | str | `http://localhost:8003` |
| `NIROO_API_CHAT_INTERNAL_URL` | str | `http://localhost:8002` |
| `NIROO_API_SOURCING_INTERNAL_URL` | str | `http://localhost:8004` |
| `NIROO_API_PLATFORM` | `standalone` \| `resana` | `standalone` |
| `NIROO_API_AI_MODE` | `auto` \| `rules` \| `claude` \| `openrouter` | `auto` |
| `NIROO_API_AI_MODEL` | str | empty: the Claude model the deployment calls, required with a Claude key |
| `NIROO_API_AI_EFFORT` | `low` \| `medium` \| `high` \| `xhigh` \| `max` | `low` |
| `ANTHROPIC_API_KEY` | secret, optional | not set |
| `OPENROUTER_API_KEY` | secret, optional | not set |
| `OPENROUTER_MODELS` | list of str | `[]` |
| `OPENROUTER_URL` | str | `https://openrouter.ai/api/v1` |
| `NIROO_API_AI_DEADLINE_SECONDS` | float | `12.0` |

</details>

<details>
<summary><code>niroo-api</code></summary>

| Variable | Type | Default |
| --- | --- | --- |
| `NIROO_API_SERVICE_NAME` | str | `niroo-api` |
| `NIROO_API_CLIENT_ID` | str | `niroo-api` |
| `NIROO_API_ROOT_PATH` | str | empty |
| `NIROO_API_DATABASE_URL` | str | `postgresql+asyncpg://niroo:niroo@localhost:5432/niroo` |
| `NIROO_API_DB_POOL_SIZE` | int | `10` |
| `NIROO_API_DB_MAX_OVERFLOW` | int | `5` |
| `NIROO_API_CORS_ORIGINS` | list of str | `[]` |
| `NIROO_API_PHONE_PEPPER` | secret | dev-only value |
| `NIROO_API_LINK_SECRET` | secret | dev-only value |
| `NIROO_API_CAPTCHA_SECRET` | secret | dev-only value |
| `NIROO_API_CAPTCHA_DIFFICULTY` | int | `14` |
| `NIROO_API_PAY_LIMITS_TOMAN` | tuple | `(2000000, 200000000)` |
| `NIROO_API_RUN_RELAY` | bool | `true` |
| `NIROO_API_RUN_CONSUMERS` | bool | `true` |
| `NIROO_API_INLINE_EXECUTION` | bool | `false` |
| `NIROO_API_BALE_BOT` | str | `niroo_bot` |
| `NIROO_API_TELEGRAM_BOT` | str | `niroo_bot` |
| `NIROO_API_KADR_API_URL` | str | empty |
| `NIROO_API_WEB_URL` | str | `http://localhost:8080` |
| `NIROO_API_OPS_SCOPE` | str | `niroo.ops` |
| `NIROO_API_CHAT_TICKET_SECRET` | secret | dev-only value |
| `NIROO_API_CHAT_PUBLIC_URL` | str | `http://localhost:8080/chat` |
| `NIROO_API_API_PUBLIC_URL` | str | `http://localhost:8080/api` |
| `NIROO_API_ZARINPAL_MERCHANT_ID` | secret, optional | not set |
| `NIROO_API_ZARINPAL_SANDBOX` | bool | `true` |
| `NIROO_API_OTP_TTL_SECONDS` | int | `300` |
| `NIROO_API_WEBHOOKS_ALLOW_PRIVATE` | bool | `false` |
| `NIROO_API_WEBHOOK_TIMEOUT_SECONDS` | float | `10.0` |
| `NIROO_API_CORE_REGISTER` | bool | `true` |
| `NIROO_API_LEGACY_COMPANION` | bool | `false` |
| `NIROO_API_GATEWAY_BASE_URL` | str, optional | not set |
| `NIROO_API_CORE_ISSUER` | str, optional | not set |
| `NIROO_API_CORE_JWKS_URL` | str, optional | not set |

</details>

<details>
<summary><code>niroo-agent</code></summary>

| Variable | Type | Default |
| --- | --- | --- |
| `NIROO_AGENT_SERVICE_NAME` | str | `niroo-agent` |
| `NIROO_AGENT_CLIENT_ID` | str | `niroo-agent` |
| `NIROO_AGENT_WEB_URL` | str | `http://localhost:8080` |
| `NIROO_AGENT_RUN_CONSUMERS` | bool | `true` |
| `NIROO_AGENT_RUN_SCHEDULER` | bool | `true` |
| `NIROO_AGENT_SWEEP_INTERVAL_SECONDS` | int | `60` |
| `NIROO_AGENT_FLUSH_INTERVAL_SECONDS` | int | `30` |
| `NIROO_AGENT_RESPECT_QUIET_HOURS` | bool | `true` |
| `NIROO_AGENT_CANDIDATE_QUIET_START` | str | `21:00` |
| `NIROO_AGENT_CANDIDATE_QUIET_END` | str | `08:00` |
| `NIROO_AGENT_TURN_TTL_SECONDS` | int | `86400` |

</details>

<details>
<summary><code>niroo-chat</code></summary>

| Variable | Type | Default |
| --- | --- | --- |
| `NIROO_CHAT_SERVICE_NAME` | str | `niroo-chat` |
| `NIROO_CHAT_CLIENT_ID` | str | `niroo-chat` |
| `NIROO_CHAT_WEB_URL` | str | `http://localhost:8080` |
| `NIROO_CHAT_COMMS_WEBHOOK_SECRET` | secret | dev-only value |
| `NIROO_CHAT_CHAT_TICKET_SECRET` | secret | dev-only value |
| `NIROO_CHAT_MAX_VOICE_SECONDS` | int | `180` |
| `NIROO_CHAT_MAX_FILE_BYTES` | int | `10485760` |
| `NIROO_CHAT_RATE_LIMIT_PER_MINUTE` | int | `30` |
| `NIROO_CHAT_CONVERSATION_TTL_DAYS` | int | `30` |
| `NIROO_CHAT_PROCESS_INLINE` | bool | `false` |
| `NIROO_CHAT_POLL_TIMEOUT_SECONDS` | float | `25.0` |
| `NIROO_CHAT_AGENT_TURN_TIMEOUT_SECONDS` | float | `45.0` |
| `NIROO_CHAT_STREAM_LENGTH` | int | `300` |
| `NIROO_CHAT_CHAT_PUBLIC_URL` | str | `http://localhost:8080/chat` |
| `NIROO_CHAT_IDENTITY_INTERNAL_URL` | str | `http://localhost:8091` |
| `NIROO_CHAT_BOT_MODE` | `polling` \| `webhook` \| `off` | `polling` |
| `NIROO_CHAT_WEBHOOK_SECRET` | secret | dev-only value |
| `NIROO_CHAT_TELEGRAM_TOKEN` | secret, optional | not set |
| `NIROO_CHAT_TELEGRAM_API_URL` | str | `https://api.telegram.org` |
| `NIROO_CHAT_TELEGRAM_USERNAME` | str, optional | not set |
| `NIROO_CHAT_BALE_TOKEN` | secret, optional | not set |
| `NIROO_CHAT_BALE_API_URL` | str | `https://tapi.bale.ai` |
| `NIROO_CHAT_BALE_USERNAME` | str, optional | not set |
| `NIROO_CHAT_KAVENEGAR_API_KEY` | secret, optional | not set |
| `NIROO_CHAT_KAVENEGAR_SENDER` | str, optional | not set |
| `NIROO_CHAT_KAVENEGAR_OTP_TEMPLATE` | str, optional | not set |
| `NIROO_CHAT_SPEECH_URL` | str, optional | not set |
| `NIROO_CHAT_SPEECH_MODEL` | str | `Systran/faster-whisper-small` |
| `NIROO_CHAT_SPEECH_LANGUAGE` | str, optional | not set |
| `NIROO_CHAT_SPEECH_API_KEY` | secret, optional | not set |

</details>

<details>
<summary><code>niroo-sourcing</code></summary>

| Variable | Type | Default |
| --- | --- | --- |
| `NIROO_SOURCING_SERVICE_NAME` | str | `niroo-sourcing` |
| `NIROO_SOURCING_CLIENT_ID` | str | `niroo-sourcing` |
| `NIROO_SOURCING_AI_DEADLINE_SECONDS` | float | `60.0` |
| `NIROO_SOURCING_WEB_URL` | str | `http://localhost:8080` |
| `NIROO_SOURCING_STORAGE` | `s3` \| `memory` | `s3` |
| `NIROO_SOURCING_S3_ENDPOINT` | str | `http://localhost:9000` |
| `NIROO_SOURCING_S3_PUBLIC_ENDPOINT` | str, optional | not set |
| `NIROO_SOURCING_S3_REGION` | str | `us-east-1` |
| `NIROO_SOURCING_S3_BUCKET` | str | `niroo-files` |
| `NIROO_SOURCING_S3_ACCESS_KEY` | secret | dev-only value |
| `NIROO_SOURCING_S3_SECRET_KEY` | secret | dev-only value |
| `NIROO_SOURCING_MAX_FILE_BYTES` | int | `10485760` |
| `NIROO_SOURCING_FILE_URL_TTL` | int | `300` |
| `NIROO_SOURCING_RUN_CONSUMERS` | bool | `true` |
| `NIROO_SOURCING_PARSE_DOCUMENTS` | bool | `true` |

</details>

<details>
<summary><code>niroo-identity</code></summary>

| Variable | Type | Default |
| --- | --- | --- |
| `NIROO_IDENTITY_SERVICE_NAME` | str | `niroo-identity` |
| `NIROO_IDENTITY_CLIENT_ID` | str | `niroo-identity` |
| `NIROO_IDENTITY_DATABASE_URL` | str | `postgresql+asyncpg://niroo:niroo@localhost:5432/niroo` |
| `NIROO_IDENTITY_ISSUER` | str | `http://localhost:8080/identity` |
| `NIROO_IDENTITY_AUDIENCE` | str | `niroo` |
| `NIROO_IDENTITY_SIGNING_KEY_PEM` | secret, optional | not set |
| `NIROO_IDENTITY_ACCESS_TTL` | int | `900` |
| `NIROO_IDENTITY_REFRESH_TTL` | int | `2592000` |
| `NIROO_IDENTITY_CODE_TTL` | int | `120` |
| `NIROO_IDENTITY_FLOW_TTL` | int | `900` |
| `NIROO_IDENTITY_OTP_TTL` | int | `300` |
| `NIROO_IDENTITY_OTP_ATTEMPTS` | int | `5` |
| `NIROO_IDENTITY_WEB_CLIENT_ID` | str | `niroo-web` |
| `NIROO_IDENTITY_WEB_CLIENT_SECRET` | secret | dev-only value |
| `NIROO_IDENTITY_WEB_REDIRECT_URIS` | list of str | `http://localhost:8080/auth/callback` |
| `NIROO_IDENTITY_LOGIN_URL` | str | `http://localhost:8080/login` |
| `NIROO_IDENTITY_SERVICE_SECRETS` | map of str to secret | dev-only values |
| `NIROO_IDENTITY_KAVENEGAR_API_KEY` | secret, optional | not set |
| `NIROO_IDENTITY_KAVENEGAR_SENDER` | str, optional | not set |
| `NIROO_IDENTITY_KAVENEGAR_OTP_TEMPLATE` | str, optional | not set |
| `NIROO_IDENTITY_TELEGRAM_BOT` | str, optional | not set |
| `NIROO_IDENTITY_BALE_BOT` | str, optional | not set |
| `NIROO_IDENTITY_TELEGRAM_BOT_TOKEN` | secret, optional | not set |
| `NIROO_IDENTITY_BALE_BOT_TOKEN` | secret, optional | not set |
| `NIROO_IDENTITY_MINI_APP_MAX_AGE` | int | `3600` |
| `NIROO_IDENTITY_DEV_CODES` | bool | `false` |
| `NIROO_IDENTITY_PHONE_PEPPER` | secret | dev-only value |

</details>

## API, MCP and events

- **REST**: [`apps/api/openapi.json`](apps/api/openapi.json) is the contract for `/v1`; errors are RFC 9457 problem details with stable codes, lists use cursor pagination, writes accept `Idempotency-Key` and updates take `If-Match`. The web app's types are generated from it (`make openapi`) and Schemathesis checks the API against it.
- **MCP**: `/api/mcp` exposes the registered tools to assistants with the owner's (or a colleague's) token. [docs/agent-actions.md](docs/agent-actions.md) lists every action of the pages with its tool, or the reason it has none. An action about a person, a message or a setting is only prepared: the owner confirms it on the approvals page. No tool returns a phone number, a file or a chat transcript, read-only colleagues can read but not act, and no tool approves a card: outward actions wait for the owner.

  | Tool | What it does |
  | --- | --- |
  | `ask_niroo` | A command or question in plain language; creates or updates hires |
  | `list_hires`, `get_hire`, `get_hire_summary` | Hires with their state, counts and next step; one hire in full; its funnel, channels and times |
  | `get_ad` | The current ad: status, text, fact sheet and wording the fairness check flagged |
  | `list_candidates` | Applicants with status, band and source |
  | `import_candidate` | A person the browser overlay read on a board's page joins the hire, once per page or mobile; nothing is sent to them |
  | `publish_ad` | Asks the owner, on an approval card, to publish the ad on more channels; on a job board the browser paired with Resana posts it with the business's own account |
  | `get_shortlist` | A hire's shortlist with reasons |
  | `set_shortlist_choice` | Mark a shortlisted candidate interview, later or no |
  | `list_candidate_questions` | Questions candidates asked that the ad does not answer |
  | `answer_candidate_question` | Drafts the employer's answer as an approval card; it is sent only when the owner approves |
  | `list_interviews` | Interviews with time and status |
  | `list_approvals` | The cards waiting for the owner, and whether this person may decide them |
  | `list_activity` | The ledger of what Niroo did |
  | `get_insights` | How hiring went over 30, 90 or 365 days |
  | `list_talent_pool` | Past candidates who agreed to hear about future openings |
  | `get_business`, `get_plan` | The business profile; the plan, credits and usage (owner) |
  | `pause_hire`, `resume_hire` | Stop and restart a hiring project |

- **Events**: CloudEvents 1.0 on Kafka. The public events have JSON Schemas in [`contracts/events`](contracts/events), generated from [`niroo_common.contracts`](packages/py-common/src/niroo_common/contracts.py) (`make contracts`); every emitted payload is validated against its contract before it enters the outbox.

  | Type | When |
  | --- | --- |
  | `niroo.hire.started` | The first ad of a hire is approved and published |
  | `niroo.job.published` | An ad version goes live, with its channels and apply link |
  | `niroo.shortlist.ready` | A shortlist is built or refreshed |
  | `niroo.candidate.status_changed` | A candidate moves through screening, shortlist, interview and outcome |
  | `niroo.hire.completed` | A hire closes as hired, unfilled or cancelled |

- **Webhooks** (Plus plan): owners subscribe an https address to any of the five public events in Settings → Webhooks or with `POST /v1/webhooks`. Each request is a JSON envelope `{id, type, time, business_id, data}` whose `data` holds ids and statuses only, never names, phone numbers or ad text. It carries `Resana-Event-Id` and `Resana-Signature: t=<unix>,v1=<hex>`, an HMAC-SHA256 of `"<t>." + body` with the secret shown once when the webhook is created. Failed deliveries are retried with exponential backoff for 24 hours, after which the owner is told. Private, loopback and plain-http addresses are refused in production. `POST /v1/webhooks/{id}/test` sends a signed `niroo.webhook.test` event.

- **Insights**: `GET /v1/insights?days=30|90|365` returns the funnel, quality bands, per-channel results, a daily, weekly or four-weekly series in the business's own time zone, median time to shortlist and hire, and interview show-up. Owners, approvers and read-only colleagues can all read it.

- **Team**: `POST /v1/business/members` with `role` `viewer` (free, up to five) or `delegate` (Plus, up to three, with `powers`) returns a one-time invite link. The invitee signs in and reads it with `POST /v1/business/members/invitation`, then joins with `POST /v1/business/members/accept`. Read-only colleagues get `403` on every change except their own notification settings, and the MCP server refuses them every acting tool except that one.

- **Talent pool**: `GET /v1/pool` lists the people who agreed to hear about future openings and `DELETE /v1/pool/{id}` removes one; `PATCH /v1/business` with `pool_enabled` turns the offer on. Candidates answer with `POST /v1/public/candidates/{token}/pool` (`{"join": true}` or `false`). `PATCH /v1/hires/{id}` with `always_on` keeps a Plus hire open month after month.

  ```python
  from niroo_common.signing import verify

  assert verify(request.body, request.headers["Resana-Signature"], secret, tolerance=300)
  ```

## Tests

| Command | What runs |
| --- | --- |
| `make lint` | ruff, mypy in strict mode, import contracts, Prettier, ESLint and TypeScript |
| `make test` | Domain rules with property-based tests; every service against a real Postgres in Testcontainers, with its HTTP neighbours answered at the network boundary; the Kafka bus against Redpanda and the rate limits, locks and idempotency keys against Valkey; Schemathesis against the OpenAPI contract; event payloads against their JSON Schemas; all services wired together in one process; prompt golden sets against the rules; and the web unit tests. Coverage must stay at 85% or more overall and 95% for the domain |
| `make e2e` | Playwright on desktop and mobile against the Compose stack: sign-up, intake, publishing, candidate chat, shortlist, interviews, hiring and the talent pool, with axe accessibility checks |
| `make visual` | Playwright screenshots of the public pages in light, dark and phone layouts, compared inside the pinned Playwright image so they match CI |
| `make test-llm` | The same flows with OpenRouter free models, and the prompt evaluations in [`prompts/`](prompts) with their pass-rate gates; needs `OPENROUTER_API_KEY` |
| `k6 run -e JOB_CODE=<code> load/smoke.js` | Load test of the public job page and captcha with latency thresholds; [`load/candidate-chat.js`](load/candidate-chat.js) runs whole candidate conversations |

CI also lints the Dockerfiles with hadolint and the chart with chart-testing, checks that the chart renders the same way twice, holds the landing page, a live job page and the report form to Lighthouse scores of 95 or more (100 for accessibility), and [`security.yml`](.github/workflows/security.yml) runs a ZAP baseline scan against the running product. The prompt evaluations run nightly in [`ai.yml`](.github/workflows/ai.yml). Add `OPENROUTER_API_KEY` as a repository secret for that workflow; the key is never committed.

## Deploy

The chart in [`deploy/helm/niroo`](deploy/helm/niroo) installs every component with a CloudNativePG cluster, Gateway API routes, network policies, CronJobs for project deadlines, refunds, usage and data retention, and its own SLOs, alerts and dashboard. The cluster needs the CloudNativePG, External Secrets, Gateway API, Prometheus Operator and Sloth CRDs; each optional piece can be switched off in `values.yaml`.

```sh
helm install niroo oci://ghcr.io/resana-ai/charts/niroo --version "${VERSION:?Set VERSION to a published chart version}" \
  --namespace niroo --create-namespace \
  --set host=niroo.example.com --set publicUrl=https://niroo.example.com
```

Secrets come from Vault through External Secrets: the path in `secrets.path` (default `products/niroo`) holds one key per environment variable from the tables above. Releases are cut by release-please; [`release.yml`](.github/workflows/release.yml) builds multi-arch images, signs them and the chart with cosign, attaches SBOMs and SLSA provenance, and uploads `openapi.json` and the event schemas to the GitHub release.

## Observability

- Every service exports Prometheus metrics, JSON logs with phone numbers, codes, tokens and passwords scrubbed, and OpenTelemetry traces when an OTLP endpoint is configured.
- SLOs (Sloth): API and chat availability 99.9%, and 95% of candidate replies within 5 seconds.
- Alerts for latency, restarts, failed CronJobs, consumer lag, the database, stalled screening, stalled message delivery and fairness check results; each links to its [runbook](docs/runbooks/README.md).
- A Grafana dashboard ships with the chart.

## Security and privacy

- Owners sign in with one-time codes; sessions are encrypted `HttpOnly` cookies; every token is checked for issuer, audience, expiry and scope.
- A human approves every outward action: ads, invites, rejections and hires ([ADR 0005](docs/adr/0005-a-human-approves-every-outward-action.md)).
- Candidates are told they are talking to an AI, give consent first, and can withdraw, unsubscribe or erase their data from their own page.
- Keeping a candidate for future openings needs a second, separate yes, lasts 12 months at most, stays within the one business and ends when they leave, unsubscribe or erase their data ([ADR 0011](docs/adr/0011-talent-pool-with-separate-consent.md)).
- Assessments use only job-related evidence; protected characteristics never reach ads, questions or rankings, even when candidates volunteer them. A weekly counterfactual check across the platform and an anonymous candidate survey watch for any leak ([ADR 0008](docs/adr/0008-fairness-by-construction.md)).
- Every page carries a per-request nonce Content-Security-Policy with `strict-dynamic` scripts and no inline style elements.
- Containers run as uid 10001 with read-only file systems and default-deny network policies, and Kyverno admits only images signed by the release workflow; gitleaks, Trivy, CodeQL, dependency review and a ZAP baseline scan run in [`security.yml`](.github/workflows/security.yml).

The full analysis is in the [threat model](docs/threat-model.md).

## Contributing

Branch from `main`, use [Conventional Commits](https://www.conventionalcommits.org) for commits and pull request titles, and run `make lint test` before pushing. Decisions that change the architecture get an [ADR](docs/adr/README.md). Code carries no comments or docstrings: names, types and tests explain it.

## License

Proprietary. See [LICENSE](LICENSE).
