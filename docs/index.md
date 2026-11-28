# kubemox

**Kubernetes workers on Proxmox VE that come and go with the load** — for clusters
built with [kubespray](https://github.com/kubernetes-sigs/kubespray).

When pods can't be scheduled, kubemox clones a cloud-init template in Proxmox, gives
the VM a fixed IP and joins it to the cluster with kubespray `scale.yml`. When a
worker it created sits idle, kubespray drains and removes it and the VM is deleted.
It runs as one small controller **inside the cluster**, or from the **CLI / Ansible
playbooks** on your jumphost or a self-hosted GitHub runner.

<div class="grid cards" markdown>

-   :material-rocket-launch: **[Quick start](getting-started/quickstart.md)**

    Template, API token, `config.yaml`, then `kubemox --dry-run up`.

-   :material-kubernetes: **[In the cluster](run/in-cluster.md)**

    `kubectl apply -k deploy/` — scale up on unschedulable pods, down when idle.

-   :material-github: **[GitHub Actions](run/github-actions.md)**

    Scale from a workflow on a self-hosted runner, like shift-mox deploys.

-   :material-lifebuoy: **[Troubleshooting](troubleshooting.md)**

    Logs, dry runs and the usual problems.

</div>

## Features

| Feature | What you get |
|---|---|
| **kubespray native** | New nodes join with `facts.yml` + `scale.yml --limit`, removal with `remove-node.yml` — no second installer |
| **Your inventory stays yours** | Your kubespray inventory is used as-is; a dynamic inventory adds the kubemox VMs to `kube_node` |
| **Proxmox is the source of truth** | VMs carry the tag `kubemox` and their IP in cloud-init; no state file |
| **Safe by default** | Only VMs tagged `kubemox` and nodes labelled `kubemox.io/managed=true` are ever removed; failed joins are rolled back |
| **Smart enough** | Bin-packs pending pods onto new nodes, respects `min_nodes`/`max_nodes`, cooldowns and `safe-to-evict` |
| **Placement** | The allowed Proxmox node with the fewest kubemox VMs, then the most free memory |
| **Observable** | Prometheus metrics on `:8080/metrics`, dry-run mode |
| **Two ways to run** | In-cluster controller, or `kubemox up` / `kubemox down` from CLI, Semaphore or GitHub Actions |

```mermaid
flowchart LR
  P[Unschedulable pods] --> C[kubemox controller]
  C -->|provision.yml| PVE[(Proxmox VE API)]
  PVE --> VM[New VM: clone + cloud-init]
  C -->|facts.yml + scale.yml --limit| K[kubespray]
  K -->|SSH| VM
  VM --> N[Node joins cluster]
```

!!! note "Workers only"
    kubemox scales worker nodes. Control plane and etcd nodes stay under your own
    kubespray runs.
