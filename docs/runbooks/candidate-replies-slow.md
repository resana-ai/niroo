# NirooCandidateRepliesSlow

**Meaning.** Fewer than 95% of candidate chat messages on the web (`POST /v1/public/candidates/{token}/messages`) got Niroo's reply within 5 seconds.

**Impact.** Candidates wait, and slow conversations are abandoned: the screening completion rate drops.

## Confirm

On **Niroo · overview**, open *Candidate reply latency*. Then check whether the slowness is in the model calls:

```bash
kubectl -n niroo logs deploy/niroo-agent --since=15m | jq 'select(.event | test("llm|screener|turn"))'
```

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| OpenRouter free models are slow or rate limited | Long `llm` calls, 429 responses, model fallbacks | Niroo already falls back between free models and to its rules. If it persists, switch to rules only: `helm upgrade ... --set ai.mode=rules` (answers stay correct, wording is simpler) |
| Agent overloaded | High CPU on `niroo-agent`, HPA at max | Raise `components.agent.autoscaling.maxReplicas` |
| Database slow | API latency up across all routes | Follow [latency.md](latency.md) |

## Afterwards

Restore `ai.mode=auto` once OpenRouter is healthy and confirm with the nightly `ai` workflow.
