# How it works

```mermaid
sequenceDiagram
  participant S as Scheduler
  participant C as kubemox
  participant P as Proxmox API
  participant K as kubespray
  S->>S: pod Unschedulable
  C->>S: list pods + nodes (every poll_seconds)
  C->>C: bin-pack pending pods -> N nodes
  C->>P: pick node, VMID, IP; clone template (provision.yml)
  P-->>C: VM running, SSH up, cloud-init done
  C->>K: facts.yml (all hosts)
  C->>K: scale.yml --limit new nodes
  K-->>S: node Ready, label kubemox.io/managed=true
```

## State

There is no state file. Proxmox is the source of truth:

- every kubemox VM has the tag **`kubemox`**,
- its IP is in cloud-init **`ipconfig0`**,
- the dynamic inventory turns those VMs into `kube_node` hosts,
- kubespray puts the label **`kubemox.io/managed=true`** on the node.

So you can restart the controller, run the CLI from your laptop and the controller in
the cluster (one at a time), or delete the pod in the middle of a run: the next run
sees exactly what exists.

## Placement and addresses

- **Proxmox node**: from `proxmox.nodes` (or all online), skip nodes without enough free
  memory for `vm.memory_mb`, then the one with the fewest kubemox VMs, then the most free memory.
- **VMID**: first free id in `vmid_min..vmid_max`.
- **IP**: first free address in the pool that no kubemox VM uses (and not the gateway).
- **Name**: `<node_prefix>-<vmid>`, e.g. `k8s-auto-7003`.

## Failure handling

If `provision.yml` or `scale.yml` fails, kubemox runs `remove-node.yml` with
`allow_ungraceful_removal=true` (ignored when the node never joined) and deletes the VMs
it created in that run (`rollback_failed_scale_up: true`). The controller logs the error,
counts it in `kubemox_operations_total{result="failed"}` and keeps running.
