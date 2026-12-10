# Proxmox preparation

## Template

Run on a Proxmox node; it builds an Ubuntu 24.04 cloud-init template:

```bash
./scripts/create-template.sh 9000 local-lvm vmbr0
```

With `libguestfs-tools` installed it also bakes in `qemu-guest-agent`.

!!! tip "Shared or local storage"
    Proxmox can only clone a template on **local** storage on its own node. Either put
    one template on shared storage (`template: 9000` and `template_node: node04`), or
    create one per node and map them: `template: {node01: 9001, node02: 9002}`.

## API token

A user with only the rights kubemox needs:

```bash
pveum role add KubeMox -privs "VM.Allocate VM.Clone VM.Audit VM.PowerMgmt VM.Config.CPU \
  VM.Config.Memory VM.Config.Disk VM.Config.Network VM.Config.Cloudinit VM.Config.Options \
  Datastore.AllocateSpace Datastore.Audit SDN.Use Sys.Audit"
pveum user add kubemox@pve
pveum aclmod / -user kubemox@pve -role KubeMox
pveum user token add kubemox@pve autoscaler --privsep 0
```

This gives `PVE_TOKEN_ID=kubemox@pve!autoscaler` and the secret UUID.
Add `Pool.Allocate` if you set `proxmox.pool`. IPs are read from cloud-init, so no
guest-agent rights are needed.

## IP pool

Pick a range in the node network that DHCP never hands out, for example
`192.168.1.200–192.168.1.219`, and set it as `network.pool_start` / `pool_end`.
