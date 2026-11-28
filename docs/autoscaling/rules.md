# Scaling rules

## Scale up

A pod counts when it is:

- `Pending`, with condition `PodScheduled=False`, reason `Unschedulable`,
- in that state for at least `pending_grace_seconds`,
- not owned by a DaemonSet,
- in `scaling.namespaces` (when set),
- helpable by a new worker: its `nodeSelector` matches the labels a new node gets
  (`kubemox.io/managed`, your `node_labels`, `kubernetes.io/os=linux`), and its
  requests fit in one new VM.

The pods are bin-packed (first fit decreasing) on VMs of `vm.cores` × `vm.memory_mb`,
of which **85 %** counts as allocatable (kubelet reserve, DaemonSets). That gives the
number of nodes, capped by `max_scale_up_step` and `max_nodes`.

Below `min_nodes` it also scales up, without pending pods.

## Scale down

Only nodes with `kubemox.io/managed=true` are candidates. A node is removed when:

- its requested CPU **and** memory (DaemonSet and mirror pods not counted) are below
  `scale_down_utilization` of allocatable,
- for `scale_down_unneeded_seconds` in a row,
- no pending pods exist that a new node could run,
- its pods' requests fit in the free space of the other schedulable nodes,
- none of its pods has `cluster-autoscaler.kubernetes.io/safe-to-evict: "false"` or
  `kubemox.io/safe-to-evict: "false"`, and none is a bare pod without a controller,
- the count stays at or above `min_nodes`.

One node at a time, the least used first. kubespray `remove-node.yml` cordons and drains
it (PodDisruptionBudgets apply), removes it and resets it; then the VM is deleted.

## Cooldowns

- after a scale-up: no new scale-up for `scale_up_cooldown_seconds`,
- after any operation: no scale-down for `scale_down_cooldown_seconds`.

!!! info "Not a full scheduler simulation"
    Like the Cluster Autoscaler kubemox works with requests, but it doesn't simulate
    affinity, anti-affinity, taints or topology spread. Pods that only fit because of
    those may wait for a manual `kubemox up`.
