# Niroo · AI agents

[Introduction](index.md) · [Features](features.md) · **AI agents** · [Interfaces](interfaces.md) · [Deployment](deployment.md) · [فارسی](../fa/agents.md)

A café needs a morning supervisor in three weeks. Enter the hours and headcount, compare the project budget with the available allowance, then review the advertisement before choosing a channel.

<p align="center"><img src="../figures/ai.svg" alt="Request, assistant and review" width="496"></p>

## Try this request

> List my active hiring projects in Niroo. Show the expiry date, pending approval count and suggested next step for each. Flag any missing dates.

Open Copilot and check the active account, product and workspace. Choose a record you can inspect yourself. If several records match, identify the intended one before continuing.

![Niroo](../../images/assistant-guide.png)

## Review Niroo hires

```mermaid
sequenceDiagram
    actor Person
    participant Run as Workflow
    participant P0 as Niroo
    Person->>Run: niroo_hires
    Note over Person,Run: Check account, permissions and inputs
    Run->>P0: list_hires
    P0-->>Run: Result or request for review
    Run-->>Person: Inspect the record and any outstanding decision
```

The diagram follows the published workflow definition. A free-form model request can choose a different route. Read the inputs and tool order below before starting.

Treat a prepared post and a delivered post separately. Check the channel receipt. If no delivery is recorded, check authorization and the remaining project allowance before trying again.

Separate a new project from an extension. The extension adds time to the selected active project and preserves existing usage. Check the receipt before attempting another payment.

## Registered workflows

### Review branches and recent hires

`staffing` · `resana.hire_copilot` · Tool sequence

**Inputs** —

1. `fori.list_branches`
2. `niroo.list_hires`

### Review Niroo hires

`niroo_hires` · `resana.hire_copilot` · Tool sequence

**Inputs** —

1. `niroo.list_hires`

### Review a hiring project's progress

`niroo_hire` · `resana.hire_copilot` · Tool sequence

**Inputs** `hire_id`

1. `niroo.get_hire_summary`

## Access and effects

<p align="center"><img src="../figures/access.svg" alt="Consent, scopes and restrictions" width="496"></p>

The list below describes registered tools. Product installation, consent, delegated scopes and the current role determine what a particular assistant can use. Direct product access and assistant access are checked separately.

`critical` × 16 · `outward` × 4 · `read` × 20 · `write` × 18

For a proposed change, compare the destination, contents, subject and effect with the source. Decline a stale proposal. After approval, open the resulting record in the product. For external actions, check the separate delivery or acceptance receipt.

[Interface and permission inventory](interfaces.md)

## Connect a model in Core

Configure inference on the Core service. Supply the credential through the server's secret manager. Keep it out of the browser, repository, image and logs. Free routes depend on provider capacity and the models currently in its catalogue.

```dotenv
CORE_AI_FREE_MODELS_ONLY=true
CORE_AI_OPENROUTER_DATA_COLLECTION=deny
CORE_AI_TRACE_CONTENT=false
```

For OpenRouter, provide `CORE_AI_OPENROUTER_API_KEY` on the server. Use a synthetic record and inspect the selected route, usage, cost, result and run identifier. A guided workflow may complete entirely through tools. Look for the actual inference receipt to confirm a model call.

## When a run stops

| Symptom | Next check |
| --- | --- |
| Tool unavailable | Check installation, account, scope and consent in that order. |
| Waiting for a decision | Inspect the revision, the eligible reviewer and required votes. |
| Incomplete model response | Keep the original draft. Inspect the finish reason and route capacity. |
| Unknown outcome after retry | Read the run history and target record before submitting another change. |

Check identity and API readiness before opening chat. Verify an unpublished project survives reconnecting the web client. For delayed assistant replies compare the agent queue and model latency before changing the number of chat instances.

[Introduction](index.md) · [Features](features.md) · **AI agents** · [Interfaces](interfaces.md) · [Deployment](deployment.md)
