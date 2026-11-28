# kubemox

[![Lint](https://github.com/jwklijnsma/kubemox/actions/workflows/lint.yml/badge.svg)](https://github.com/jwklijnsma/kubemox/actions/workflows/lint.yml)
[![Docs](https://github.com/jwklijnsma/kubemox/actions/workflows/docs.yml/badge.svg)](https://jwklijnsma.github.io/kubemox/)
[![image](https://github.com/jwklijnsma/kubemox/actions/workflows/image.yml/badge.svg)](https://github.com/jwklijnsma/kubemox/pkgs/container/kubemox)

**Kubernetes workers on Proxmox VE that come and go with the load**, for clusters built
with [kubespray](https://github.com/kubernetes-sigs/kubespray).

When pods can't be scheduled, kubemox clones a cloud-init template in Proxmox, gives the
VM a fixed IP and joins it with kubespray `scale.yml`. When a worker it created is idle,
kubespray drains and removes it and the VM is deleted. Run it **in the cluster** as one
small controller, or from the **CLI / Ansible playbooks** (jumphost, Semaphore, GitHub Actions).

📖 **Documentation: <https://jwklijnsma.github.io/kubemox/>**

```text
unschedulable pods ─► kubemox ─► provision.yml ─► Proxmox: clone + cloud-init + start
                                 kubespray facts.yml + scale.yml --limit <new node>
idle kubemox node  ─► kubespray remove-node.yml ─► deprovision.yml (VM deleted)
```

## Quick look

```bash
pip install -e . && ansible-galaxy collection install -r ansible/requirements.yml
export KUBEMOX_CONFIG=./config.yaml PVE_TOKEN_ID='kubemox@pve!autoscaler' PVE_TOKEN_SECRET=...
kubemox --dry-run up 2       # show the plan and every ansible command
kubemox up 2                 # add two workers
kubemox list
kubemox down k8s-auto-7001   # drain, remove, delete the VM
```

In the cluster:

```bash
kubectl apply -k deploy/     # after creating the kubemox-proxmox and kubemox-ssh secrets
```

## Highlights

- Uses **your existing kubespray inventory**; a dynamic inventory adds kubemox VMs to `kube_node`.
- **Proxmox is the source of truth**: VMs tagged `kubemox`, IP in cloud-init — no state file.
- Only VMs tagged `kubemox` and nodes labelled `kubemox.io/managed=true` are ever removed;
  failed joins are rolled back.
- Bin-packing scale-up, `min_nodes`/`max_nodes`, cooldowns, `safe-to-evict`, dry run,
  Prometheus metrics.
- Workers only: the control plane and etcd stay under your own kubespray runs.

## Development

```bash
make install test lint
zensical serve               # docs preview (pip install -r requirements-docs.txt)
```

License: Apache-2.0
