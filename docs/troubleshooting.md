# Troubleshooting

Start with the log and a dry run:

```bash
kubectl -n kubemox logs deploy/kubemox --tail=200
kubemox -v --dry-run up 1
kubemox inventory
```

??? question "`no online Proxmox node with enough free memory`"
    No allowed node has `vm.memory_mb` free. Lower the VM size, allow more nodes in
    `proxmox.nodes`, or free memory.

??? question "`IP pool ... is exhausted` / `no free VMID left`"
    Widen `network.pool_*` or `proxmox.vmid_*`, or lower `max_nodes`. Leftover VMs
    with the `kubemox` tag also hold addresses: check `kubemox list`.

??? question "Clone fails: `target` only allowed with shared storage"
    The template is on local storage on another node. Use per-node templates
    (`template: {node01: 9001, ...}`) or move the template to shared storage.

??? question "`Wait for SSH` times out"
    The VM booted without the right network: check `bridge`/`vlan`, the gateway, and that
    the template has cloud-init (`ide2: cloudinit`). Open the VM console in Proxmox.

??? question "`scale.yml` fails on a fact or version check"
    The kubespray version or `group_vars` don't match the cluster. Use the release the
    cluster was built with and the inventory it was deployed from.

??? question "Pods stay pending but nothing scales"
    Check the log line `pending pod(s) can not be helped by a new worker`. Their
    `nodeSelector` or requests don't fit a new VM. Also check `max_nodes` and the cooldowns.

??? question "A node is never scaled down"
    The log says which pod blocks it (`safe-to-evict=false`, `has no controller`) or the
    other nodes don't have room for its pods.

??? question "`ssh: UNPROTECTED PRIVATE KEY FILE`"
    Outside the cluster: `chmod 600` the key. In the cluster the init container does this;
    make sure the secret has `id_ed25519` and `id_ed25519.pub` keys.
