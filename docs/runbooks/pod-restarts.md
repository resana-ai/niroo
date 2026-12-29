# NirooPodRestarting

**Meaning.** A Niroo pod restarted more than three times in 30 minutes.

**Impact.** Usually none while other replicas serve traffic, but it often precedes an availability alert.

## Confirm

```bash
kubectl -n niroo get pods -l app.kubernetes.io/name=niroo
kubectl -n niroo describe pod <pod>
kubectl -n niroo logs <pod> --previous
```

## Common causes and fixes

| Cause | Signal | Fix |
| --- | --- | --- |
| Out of memory | `OOMKilled` in `describe` | Raise the component's memory limit in `values.yaml` |
| Failing startup | Startup probe failures, missing settings | Check the ConfigMap and that the `niroo-secrets` ExternalSecret is `Ready` (`kubectl -n niroo get externalsecret`) |
| Dependency down at start | Readiness never passes | Fix the dependency first; the pod recovers on its own |
| Bad image | Errors right after a rollout | `kubectl -n niroo rollout undo deploy/<name>` |
