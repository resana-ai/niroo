# Niroo threat model

Method: STRIDE per trust boundary, reviewed against OWASP ASVS level 2. Update this page with every feature that touches personal data, money, messaging or model output.

## What we protect

| Asset | Why it matters |
| --- | --- |
| Candidates' answers, CVs, voice notes and phone numbers | Personal data of people who are not our customers and never signed a contract with us |
| Owners' accounts and approval powers | Whoever holds them can publish ads, message candidates and record hires in the business's name |
| Hiring decisions and their evidence | Must be fair, explainable and attributable to a named human |
| Trust in Niroo's messages | Job-scam bots imitate recruiters; candidates must be able to trust that Niroo never asks for money or codes |
| Credits and payments | Real money through Zarinpal |

## Trust boundaries

```mermaid
flowchart LR
  subgraph Internet
    O[Owner browser]
    C[Candidate browser]
    M[Telegram · Bale]
    P[OpenRouter · Kavenegar · Zarinpal · Whisper]
  end
  subgraph Edge
    G[Gateway: TLS, HSTS, path routing]
  end
  subgraph Cluster["Niroo namespace (default-deny network policies)"]
    W[web BFF]
    I[identity]
    A[api]
    CH[chat]
    AG[agent]
    S[sourcing]
  end
  subgraph Data
    DB[(Postgres with forced RLS)]
    K[(Kafka)]
    V[(Valkey)]
    F[(S3)]
  end
  O --> G
  C --> G
  M -->|webhook with secret path| CH
  G --> W & I & A & CH
  W --> A
  CH --> AG --> A
  A --> DB
  I --> DB
  A & AG & S --> K
  S --> F
  A & AG & S -.-> P
```

## STRIDE

### Owner sign-in and sessions (web, identity)

| Threat | Mitigation in Niroo | Where |
| --- | --- | --- |
| **S** Stolen or guessed sign-in codes | Six-digit codes expire after five minutes, five attempts per flow, rate limits per phone and IP, codes are single use | `niroo_identity.service` |
| **S** Session theft | Session is an encrypted, `HttpOnly`, `SameSite=Lax`, `Secure` cookie; tokens never reach browser JavaScript; refresh-token reuse revokes the whole family | `apps/web/src/lib/session.ts`, `niroo_identity` |
| **S** Forged Mini App launches | Telegram launch data is checked with the bot token as Telegram documents and refused after an hour; an empty token disables Mini App sign-in; a launch signs in only a Telegram account the owner linked after a phone sign-in; `/auth/mini` accepts same-origin requests only and redirects only to the owner's own pages | `niroo_common.signing`, `niroo_identity.service`, `apps/web/src/app/auth/mini` |
| **T** Script injection into a page | Per-request nonce Content-Security-Policy with `strict-dynamic`, no inline style elements, `frame-ancestors 'none'`; the end-to-end journeys fail on any violation and ZAP scans every build | `apps/web/src/proxy.ts` |
| **T** Forged tokens | RS256 tokens with keys stored in Postgres and published as JWKS; every service checks issuer, audience, expiry and scope | `niroo_common.security` |
| **R** Owner denies a decision | Every approval, rejection and hire records the human's id and name in the activity log; agent tokens cannot decide | [ADR 0005](adr/0005-a-human-approves-every-outward-action.md) |
| **E** Delegate exceeds their power | Powers are checked per action (`publish`, `invite`, `decide`, ...) on every request | `niroo_api.services.context` |
| **E** A read-only colleague changes something | Every write from a viewer is refused in one place, except their own notification settings; MCP refuses them its acting tools; the web hides controls, but the API is the boundary | `niroo_api.api.deps`, `niroo_api.mcp` |
| **I** A colleague sees candidates' contact details | Viewers get candidates without phone numbers and cannot open files or transcripts; they receive only informational owner messages, never approval cards | `niroo_api.api.v1.candidates`, `niroo_api.api.internal.routes` |
| **S** A leaked invite link | Links are random, stored as hashes, work once and expire after seven days; accepting needs a phone sign-in and an account already in the business is refused | `niroo_api.services.business` |

### Business data in the API

| Threat | Mitigation | Where |
| --- | --- | --- |
| **I** One business reads another's candidates | Forced row-level security on every tenant table; the API role is not a superuser | [ADR 0003](adr/0003-tenant-isolation-with-row-level-security.md) |
| **T** Lost updates | `ETag` and `If-Match` on hires, decisions and business settings; `Idempotency-Key` on writes | `niroo_api.api.middleware` |
| **D** Request floods | Per-route rate limits backed by Valkey, problem responses with `Retry-After` | `niroo_api.api.deps` |
| **I** Detailed errors leak internals | RFC 9457 problem details with stable codes and a `trace_id`; no stack traces in responses | `niroo_common.problems` |

### Candidates on the public pages and in chat

| Threat | Mitigation | Where |
| --- | --- | --- |
| **S** Bots applying in bulk | Proof-of-work captcha on apply and report, rate limits per IP | `niroo_api.services.captcha` |
| **I** Learning about an applicant by typing their number | A number typed in the public form finds nobody: the second person gets a record of their own and the same answer as anyone new. The first record is not read or changed; only the owner sees a note that two applicants gave one number | `niroo_api.services.candidates` |
| **S** Using a leaked candidate link | `python -m niroo_api.jobs.replace_link <candidate id>` stops the old link at once and sends the new one through the channel already on the record; erasing the person ends the link too | `niroo_api.jobs.replace_link` |
| **S** Guessing another candidate's link | Candidate links are 256-bit keyed values made from the candidate's id and a version, and only their hash is stored; chat tickets are short-lived HMAC-signed tickets bound to one conversation | `niroo_common.tickets` |
| **I** Exact address or other candidates exposed | Public job pages show only the approved fact sheet without the exact address, which goes only to invited candidates; lists and bot cards show candidates as first name and initial | `niroo_api.services.public` |
| **T** Malicious uploads | CVs up to 10 MB, content type and magic bytes checked, parsed in the sourcing service, stored under tenant-scoped keys, served only through short-lived signed URLs | `niroo_sourcing.routes` |
| **E** Prompt injection in answers or CVs | Model output is schema-validated and only accepted if it matches the rules' own validation; answers to candidates come only from the approved fact sheet and must contain no new numbers; owners always see the candidate's original words | [ADR 0004](adr/0004-rules-first-language-models-second.md) |

### Messengers (chat)

| Threat | Mitigation | Where |
| --- | --- | --- |
| **S** Forged webhook calls | Webhook URL contains a secret path segment and unknown paths return 404; Telegram must also send the `X-Telegram-Bot-Api-Secret-Token` registered with `setWebhook`, and a wrong token from any platform is refused | `niroo_chat.main` |
| **T** Replayed updates | Every update id is processed once (Valkey `SETNX` with a 24-hour expiry) | `niroo_chat.inbound` |
| **S** Scam bots pretending to be Niroo | The first message to every candidate states that Niroo and the business never ask for money, SMS codes or ID documents; links point only to Niroo's domain | `niroo_domain.abuse` |
| **D** Message floods from one chat | Per-chat rate limit with a polite reply | `niroo_chat.inbound` |

### Webhooks (Plus plan)

| Threat | Mitigation | Where |
| --- | --- | --- |
| **E** Server-side request forgery through a webhook address | Only `https` addresses that resolve to public IPs; checked on creation and before every delivery; redirects are not followed | `niroo_api.services.webhooks` |
| **S** Forged webhook calls to the receiver | Every request is signed with a per-webhook secret over the timestamp and body; the secret is derived, never stored, and shown once | [ADR 0010](adr/0010-signed-webhooks-with-minimal-payloads.md) |
| **I** Personal data leaving through webhooks | Envelopes carry ids and statuses only; receivers read details through the API with their own scopes | `niroo_common.contracts.webhook_data` |
| **D** A slow or failing receiver | Ten-second timeout, at most 20 deliveries per business per sweep, exponential backoff, given up after 24 hours | `niroo_api.services.webhooks` |

### Ads and fairness

| Threat | Mitigation | Where |
| --- | --- | --- |
| **T** Fraudulent ads (registration fees, ID copies, "guaranteed income") | Every ad and model rewrite is checked by the anti-fraud rules before it can be approved; the public report form feeds the review queue | `niroo_domain.abuse` |
| **I/E** Discriminatory requirements | Requests about gender, age, marital status, ethnicity, religion, looks or disability are refused with an explanation and never reach ads, questions or assessments | [ADR 0008](adr/0008-fairness-by-construction.md) |
| **T** Protected facts a candidate volunteers | Self-disclosures are withheld before an answer is read or sent to a model; a weekly counterfactual check across the platform alerts if any assessment still moves | `niroo_domain.disclosures`, `niroo_domain.fairness` |

### Infrastructure

| Threat | Mitigation | Where |
| --- | --- | --- |
| **I** Cross-origin leaks | Every page sends `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Embedder-Policy: require-corp` and `Cross-Origin-Resource-Policy: same-origin` | `apps/web/next.config.ts` |
| **E** Container breakout | Non-root user 10001, read-only root file system, all capabilities dropped, `RuntimeDefault` seccomp, no service account token | `deploy/helm/niroo/templates/deployment.yaml` |
| **I** Lateral movement | Default-deny network policies; each component may only reach the services it calls | `deploy/helm/niroo/templates/networkpolicy.yaml` |
| **I** Secrets in Git or images | Secrets come from Vault through External Secrets; `.env` is ignored; gitleaks runs on every push; in production every service refuses to start while any secret still has its development value | `.github/workflows/security.yml`, `niroo_common.settings` |
| **T** Tampered images | Images and the chart are signed with cosign (keyless) and ship SBOMs and SLSA provenance; Trivy blocks critical and high findings; a Kyverno policy admits only images signed by the release workflow | `.github/workflows/release.yml`, `deploy/helm/niroo/templates/imagepolicy.yaml` |

## Privacy

- Data is kept only as long as the retention table in the product spec says; the `retention` CronJob deletes candidates past `retention_until`, voice files after 30 days and talent-pool entries when their 12 months end. A pool entry extends a candidate's retention only with their separate consent, only within the business they applied to, and ends as soon as they leave, unsubscribe or erase their data.
- Candidates can withdraw, unsubscribe or erase their data from their own page; erasure needs a one-time SMS code to the same phone.
- Logs scrub phone numbers, codes, tokens and passwords before they are written.

## Open items

| Item | Risk | Plan |
| --- | --- | --- |
| Legal requirements for single-gender roles | Product risk | Human policy review outside the AI, as the product spec proposes |
