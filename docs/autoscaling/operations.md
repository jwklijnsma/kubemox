# Day-2 operations

## Metrics

| Metric | |
|---|---|
| `kubemox_managed_nodes` | Ready nodes created by kubemox |
| `kubemox_unschedulable_pods` | Pending pods a new node could run |
| `kubemox_operations_total{result}` | `up`, `down`, `failed` |

Example alert:

```yaml
- alert: KubemoxScaleFailed
  expr: increase(kubemox_operations_total{result="failed"}[30m]) > 0
  labels: {severity: warning}
  annotations:
    summary: kubemox could not scale the cluster, see the controller log
```

## Keep a node

Annotate a pod with `kubemox.io/safe-to-evict: "false"` and its node is never removed.
Or switch scale-down off: `scaling.scale_down_enabled: false`.

## Pause the controller

```bash
kubectl -n kubemox scale deploy/kubemox --replicas=0
```

Wait until no kubespray run is in progress (`kubectl -n kubemox logs deploy/kubemox`).

## Upgrade the cluster

Before a kubespray `upgrade-cluster.yml`: pause the controller, upgrade with the same
two inventories (so kubemox workers are upgraded too), build/pick an image with the new
`KUBESPRAY_VERSION`, update your inventory's `group_vars`, start the controller again.

## Remove everything kubemox made

```bash
kubemox list
for n in $(kubemox list | awk '{print $2}'); do kubemox down "$n" --force; done
```
