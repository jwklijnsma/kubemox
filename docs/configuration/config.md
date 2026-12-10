# config.yaml

kubemox reads one YAML file: `$KUBEMOX_CONFIG`, default `/etc/kubemox/config.yaml`.
A full example is [`deploy/config.yaml`](https://github.com/jwklijnsma/kubemox/blob/main/deploy/config.yaml).
Unknown keys are an error, so typos don't go unnoticed.

## proxmox

| Key | Default | Meaning |
|---|---|---|
| `host` | — (required) | Proxmox API host |
| `port` | `8006` | API port (`443` behind a reverse proxy) |
| `verify_ssl` | `true` | Check the API certificate |
| `nodes` | `[]` | Proxmox nodes allowed to host workers; empty = all online nodes |
| `template` | `9000` | Template VMID, or a map `node: vmid` for per-node templates |
| `template_node` | target node | With one shared template: the node it lives on |
| `storage` | `local-lvm` | Target storage for full clones |
| `full_clone` | `true` | `false` makes linked clones (faster, tied to the template) |
| `bridge` / `vlan` | `vmbr0` / none | `net0` of the new VM |
| `pool` | none | Put VMs in a Proxmox pool |
| `vmid_min` / `vmid_max` | `7000` / `7999` | VMID range for new workers |
| `tag` | `kubemox` | Proxmox tag that marks kubemox VMs |

## vm

| Key | Default | Meaning |
|---|---|---|
| `cores` / `memory_mb` | `4` / `8192` | Size of a new worker; also used to plan how many nodes pending pods need |
| `disk` / `disk_size_gb` | `scsi0` / `50` | Disk grown after cloning |
| `ci_user` | `ubuntu` | cloud-init user |
| `ssh_public_key` | `<ssh_private_key>.pub` | Key injected with cloud-init |

## network

| Key | Default | Meaning |
|---|---|---|
| `cidr` / `gateway` | `192.168.1.0/24` / `192.168.1.1` | Node network |
| `pool_start` / `pool_end` | `192.168.1.200` / `192.168.1.220` | Static IPs for new workers |
| `nameservers` | `[192.168.1.100, 192.168.1.101]` | DNS via cloud-init |
| `searchdomain` | none | DNS search domain |

## scaling

| Key | Default | Meaning |
|---|---|---|
| `min_nodes` / `max_nodes` | `0` / `5` | Limits for kubemox workers (your fixed workers don't count) |
| `max_scale_up_step` | `2` | At most this many nodes per scale-up |
| `pending_grace_seconds` | `60` | How long a pod must be unschedulable |
| `scale_up_cooldown_seconds` | `300` | Wait after a scale-up |
| `scale_down_enabled` | `true` | Switch scale-down off |
| `scale_down_utilization` | `0.4` | A node below this requested CPU/memory share is a candidate |
| `scale_down_unneeded_seconds` | `900` | How long it must stay below |
| `scale_down_cooldown_seconds` | `600` | Wait after any operation before scaling down |
| `poll_seconds` | `30` | Controller loop interval |
| `namespaces` | `[]` | Only count pending pods in these namespaces |
| `dry_run` | `false` | Also `KUBEMOX_DRY_RUN=true` or `--dry-run` |

## kubespray

| Key | Default | Meaning |
|---|---|---|
| `dir` | `/opt/kubespray` | kubespray checkout (in the image: `/opt/kubespray`) |
| `inventory` | `/etc/kubemox/inventory` | Your kubespray inventory dir or file |
| `ssh_private_key` | `/etc/kubemox/ssh/id_ed25519` | Key for all nodes |
| `ansible_user` | `ubuntu` | SSH user |
| `node_prefix` | `k8s-auto` | Node names are `<prefix>-<vmid>` |
| `node_labels` | `{}` | Extra labels for new nodes (`kubemox.io/managed=true` is always set) |
| `rollback_failed_scale_up` | `true` | Remove VMs again when `scale.yml` fails |
| `extra_args` | `[]` | Extra `ansible-playbook` arguments for kubespray runs |
