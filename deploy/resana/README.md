# Niroo deployment

Expose only `gateway` on port 8080 at `NIROO_PUBLIC_URL`. Set Core's `NIROO_API_URL` to that origin plus `/api`. Caddy routes `/api/*` and `/chat/*` to the private services. OAuth uses the shared Core with callback `/auth/callback`. Provision `NIROO_API_DATABASE_URL` with permission to create its schema and set `NIROO_REDIS_URL`.

Match `NIROO_WEB_CLIENT_SECRET` and `CORE_CLIENT_SECRET_NIROO_API`, `CORE_CLIENT_SECRET_NIROO_AGENT`, `CORE_CLIENT_SECRET_NIROO_CHAT`, `CORE_CLIENT_SECRET_NIROO_SOURCING` on Core and the respective services. Provide independent session, signing, CAPTCHA, phone pepper and chat secrets as required in Compose. Match the communications webhook secret to the sender. Configure `NIROO_SOURCING_S3_ENDPOINT`, `NIROO_SOURCING_S3_ACCESS_KEY`, `NIROO_SOURCING_S3_SECRET_KEY` and `NIROO_SOURCING_S3_BUCKET` for a dedicated private object store.

When the object store uses an internal DNS name, set `NIROO_SOURCING_S3_PUBLIC_ENDPOINT` to its recipient-facing HTTPS origin before issuing download links. Configure `NIROO_SOURCING_S3_REGION` when the store signs outside `us-east-1`. The signed host and path must reach the same private bucket without rewriting the signature. Without a public endpoint the signing service uses the internal endpoint. Keep the bucket private in either case.

Compose passes Core’s public issuer to both MCP and web token verifiers. Both retrieve signing keys from the private Core origin. Keep these pointed at the same authority when routing through a proxy.

The services use Core in Resana mode. The production definition explicitly selects the OpenRouter free router. Inject `OPENROUTER_API_KEY` at runtime. An unavailable provider or rate limit can leave a rules-based summary in the panel. Verify the provider response and evidence links on test data before granting access to customer records. Configure actual messenger delivery at Core. Voice transcription requires a speech service. Companion links use `KADR_WEB_URL` and `FORI_WEB_URL`.

## External Core launch

Use `compose.production.yaml` from this repository as the Coolify Compose path. The development Compose file starts a separate identity system. The production file expects an existing Resana Core v2, PostgreSQL, Redis or Valkey, and a Kafka-compatible broker on a private network. It exposes container ports to the deployment proxy. It does not publish database ports or configure DNS.

1. Copy `deploy/resana/product.yaml` to Core's product manifest directory and include it in `CORE_PRODUCT_MANIFESTS`. Set the same public URLs and matching OAuth secrets on Core and this application. Require HTTPS origins without a trailing slash. `CORE_PUBLIC_URL` must exactly match the token issuer. `CORE_INTERNAL_URL` must reach the same Core service, including `/oauth/token`, `/.well-known/jwks.json` and `/platform/v1`.
2. Provision the data services. Pass SQLAlchemy async URLs beginning with `postgresql+asyncpg://` to Python. Set `KAFKA_BOOTSTRAP` to the broker address and configure a dedicated Redis database. Protect all services with network controls. Supply the environment through the deployment secret manager. Use random, unrelated keys of at least 32 bytes. Never copy development credentials to a deployment.
3. Validate with `docker compose -f compose.production.yaml config --quiet` in a deployment sandbox. Run the migration service once, let the API health check pass, and verify sign-in, organization access and sign-out with an isolated account. Check the registered product URL and the MCP endpoint from Core. Verify webhook reachability and real message delivery with test recipients before enabling outbound channels.
4. The optional companion URLs configure links to the other tools. Build and run the web service with the same public URLs so pre-rendered pages and dynamic routes agree. Rebuild after a public URL change. No provider key belongs in a frontend build argument.

Read the acceptance criteria in the suite's `docs/hire` directory. The root integration report lists the evidence from OpenSandbox and remaining checks. The Compose definition has passed configuration validation. Deployment, resource sizing and third-party delivery remain unverified.

## Hiring budget and comparable pay

The dashboard estimates the monthly base pay of outstanding positions in toman. A writer can request a market range using the salary suggestion endpoint. That operation updates the project's latest suggestion. Using its midpoint in the calculator leaves the advertised pay and the job unchanged.

For the connected product, Core's `/platform/v1/search/jobs?fields=salary` must return a unique `id`, a matching title or English title, city, visible monthly pay bounds in rial, and an ISO publication date in `posted_at` or `published_at`. Undated records are excluded. The search reads up to ten pages of fifty results. Niroo requires at least fifteen comparable ads in the past ninety days before showing an interquartile range. The independent service uses its own published ads when configured without Core.

## Check hiring priorities

Expand **Hiring priorities** on the signed-in home screen. This list covers active projects among the 20 fetched by the dashboard. It puts pending approvals, deadlines within 72 hours, ready shortlists and decisions first. A row links to the relevant project step or approvals page. The planner can be read in English or Persian independently of the surrounding English dashboard. Checking a project only hides it locally. **Restore** brings it back, and reloading resets the checks. **Copy counts only** summarizes outstanding actions without including a role title, individual or business identifier.

## Prepare a read-only Copilot review

The first dashboard section is **Hire Copilot**. Choose **AI hiring review** to request an AI recommendation based on aggregate hiring counts, or **Hiring activity** to see the counts and connected products without using a model. Both start with 30 days and also accept 7 or 90 days. **Market comparison** asks for a public role in Core. These options work with a linked organization even before the first hire. The command menu filters the same three options without sending typed searches to Copilot.

On the dashboard, choose **Review a hiring project**, then select an active project and choose **Preview in Copilot**. The `niroo_hire` playbook calls the read-only `niroo.get_hire_summary` tool for the selected project. Sync the product manifest to expose that tool in Core. The active business returned by `GET /v1/business` must match the session and be linked to a Resana organization. The link uses the opaque hire ID. The role name stays in Niroo.

Production Compose sets `RESANA_HIRE_COPILOT_URL` at runtime to the public Core origin plus `/copilot`. The launcher stays hidden without a valid endpoint. Outside local development this requires HTTPS. Configure Core with its Hire Copilot playbooks, registered MCP tools and a running agent worker. The link uses the signed-in organization, chosen language and playbook. The optional input travels in the URL fragment through sign-in. Verify the workspace and selected input in Core before choosing **Start**. Opening the link alone does not run a tool.

## Review a Niroo project in Kadr

For the optional handoff, configure `KADR_API_URL` with Kadr's API base before `/v1` and `KADR_WEB_URL` with its public web origin. Compose passes the API base to Niroo as `NIROO_API_KADR_API_URL`. Use HTTPS for public hosts. A private service hostname also works over HTTP inside the deployment network. Leave both settings unset for a Niroo-only deployment.

Install Niroo and Kadr in the same Core organization. Link the business to that organization. The business owner needs permission to create Kadr drafts there. Deploy both updated product manifests in Core. The `niroo-api` service client requests only `kadr.projects:import` for this operation. When upgrading an older installation, refresh Kadr's API registration before reloading Core's file-based policy.

Open the project and choose **Review Kadr draft**. Check the role title, city, schedule, remaining vacancies and organization before clicking **Create private draft**. If the project lacks a schedule, the preview suggests full-time. The city falls back to the business city. Cancel to edit the source first. A subsequent export to the same organization opens the existing job without overwriting edits. The project stays in Niroo. The import omits applications, contact information, compensation, notes and the original conversation. No advertisement is published or message sent.
