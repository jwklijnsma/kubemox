# kubespray inventory

kubemox doesn't replace your inventory; it **adds to it**. Every kubespray run gets two
inventory sources:

```bash
ansible-playbook <kubespray>/scale.yml \
  -i /etc/kubemox/inventory \                 # yours: control plane, etcd, fixed workers, group_vars
  -i ansible/inventory/kubemox_inventory.py   # kubemox VMs -> kube_node
```

The dynamic inventory asks Proxmox for VMs tagged `kubemox`, reads their IP from
cloud-init `ipconfig0`, and returns them in `kube_node` with `ip`, `access_ip`,
`ansible_host` and `node_labels: {kubemox.io/managed: "true"}`.

!!! warning "Don't list kubemox workers in your own inventory"
    They come and go; the dynamic inventory already has them.

## group_vars must match

Scale-up uses your `group_vars` (kube_version, CNI, container runtime, ...). Use the
exact inventory the cluster was deployed with, and the same kubespray release.

## Getting it into the pod

- **Git (recommended):** set `INVENTORY_REPO`, `INVENTORY_REF` and `INVENTORY_PATH`
  in `deploy/deployment.yaml`. The init container clones it at start. For a private repo
  add a deploy key as secret `kubemox-git`.
- **ConfigMap:** put `hosts.yaml` and the `group_vars` files in `kubemox-inventory` and map
  the flat keys to paths with `items:` (example in `deployment.yaml`).

Check the merged result:

```bash
ansible-inventory -i <your inventory> -i ansible/inventory/kubemox_inventory.py --graph k8s_cluster
```
