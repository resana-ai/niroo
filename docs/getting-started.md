# Niroo · Start a hiring project

[README](../README.md) · [Interactive guide](explore.html) · [API and tools](../apps/web/public/reference/index.html) · [Agent permissions](agent-actions.md)

Describe a role, review the budget and hiring questions, then work through applications and interviews in one place.

> **راهنمای فارسی**
> نیاز استخدامی را توضیح دهید، بودجه و سؤال‌ها را بررسی کنید و درخواست‌ها را تا مصاحبه و تصمیم دنبال کنید. فایل [راهنمای تعاملی](explore.html) را از پوشهٔ پروژه در مرورگر باز کنید و «فارسی» را انتخاب کنید.

## Install for development

Install Docker with Compose v2 and Make. The gateway defaults to port 8080, which Core also uses when running separately. Give the two stacks separate addresses before connecting them. Keep one-time code display confined to an isolated development environment.

```sh
test -f .env || cp .env.example .env
make up
docker compose ps
```

Use the [owner app](http://localhost:8080) and a dedicated test number. The development sign-in flow displays the one-time code. Keep real delivery credentials unset. [API docs](http://localhost:8080/api/docs) and [identity discovery](http://localhost:8080/identity/.well-known/openid-configuration) are behind the same gateway.

The default walkthrough uses built-in rules. To exercise the optional model path, inject a separate free-only provider credential at runtime and select `make up NIROO_AI_MODE=openrouter`. Review the [provider limits and failure behavior](../DEVELOPMENT.md#ai-in-the-production-compose-deployment). Do not put a credential in a screenshot or commit. Use `docker compose stop` to retain the development volumes.

## Turn a hiring brief into a reviewed job post

1. Sign in as a test owner. Describe one position, location, working pattern and hiring deadline. Review the structured intake before saving.
2. Set the vacancy count and salary range. Verify the currency and time period before deciding whether the role is within budget.
3. Review the ad and screening questions together. Check what candidates will see, then publish only to an isolated test destination.
4. Apply from a second session with fictional details. Compare the screening evidence with the shortlist and record a human decision. Reopen the project to check its history.

<details>
<summary>See the dark-mode interface</summary>

![Niroo hiring intake and illustrated project workflow in dark mode](images/resana-dark.png)

</details>

## System design

```mermaid
flowchart LR
    Web["Owner and candidate web"] --> Gateway["Gateway · 8080"]
    Gateway --> Identity["Identity"]
    Gateway --> API["Hiring API"]
    Gateway --> Chat["Candidate chat"]
    API --> DB[("Vacancies and project records")]
    Chat --> Agent["Agent service"]
    API --> Agent
    Agent --> Rules["Built-in hiring rules"]
    Agent -. Optional .-> Model["Free model route"]
    API --> Sourcing["Sourcing service"]
    API -. Connected workspace .-> Core["Resana Core"]
```

The local gateway routes sign-in, owner actions and candidate conversations. The API owns project status. The chat service hands screening work to the agent. Local rules work without a model key. A provider-dependent action can return an unavailable response even when ordinary hiring remains available.

## Connect to Core

Read [the registration](../deploy/resana/product.yaml) to check the browser callback, API audience, tools, scopes and events. The web origin, the service URL seen by Core and the Core URL seen by the service are separate settings. Verify every URL from the process that uses it. A server running inside a container resolves `localhost` to itself.

The development gateway includes its own identity service. To use shared workspaces, configure the registered Niroo client and a reachable issuer for that installation. Review the API audience and tool grants before enabling delegated actions.

## Follow a request

Open [the local walkthrough](explore.html) from the checkout. Choose **System design** to inspect the sign-in, API, storage and agent boundaries. In **Reference**, select a category, then press `/` to search. Follow a result to inspect its exact parameters and response. A listed operation can require an active installation, a particular role or separate provider configuration.

| Observation | First check |
| --- | --- |
| The app opens but sign-in returns to the wrong place | Compare the public issuer and exact callback with [the registration](../deploy/resana/product.yaml). Check the port and scheme. |
| A record is missing | Check the owning account, workspace, date range, status filters and visibility. Confirm the same user can open the original record. |
| The assistant cannot perform a task | Check the [action policy](agent-actions.md), enabled tools and granted scopes. Preserve the draft if a provider is unavailable. |
| A response was interrupted | Reopen the record to check its status. Compare the action and receipt before repeating anything that can create a second request. |

## Related guides

- [Workforce decisions](workforce.md)
- [Search and filters](workspace-search.md)
- [Privacy boundaries](threat-model.md)
