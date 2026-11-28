# CLI and playbooks

```text
kubemox [--dry-run] [-c config.yaml] up [N]        add N workers (default 1)
kubemox [--dry-run] down NODE [--force]            drain + remove NODE, delete its VM
kubemox list                                       managed VMs: vmid, name, node, state, IP
kubemox inventory                                  dynamic inventory JSON
kubemox controller [--metrics-port 8080]           the autoscaler loop (also outside the cluster)
```

`--force` on `down` ignores `min_nodes`. Run it from the repo folder, or set
`KUBEMOX_PLAYBOOK_DIR` to the `ansible/` folder.

## What `up` runs

```bash
# 1. per new VM, with vmid / name / IP / Proxmox node picked by kubemox
ansible-playbook ansible/playbooks/provision.yml -i localhost, -e @vm.json
# 2. refresh facts of all hosts (needed before --limit)
ansible-playbook <kubespray>/playbooks/facts.yml -i <inventory> -i ansible/inventory/kubemox_inventory.py -b
# 3. join only the new nodes
ansible-playbook <kubespray>/scale.yml -i <inventory> -i ansible/inventory/kubemox_inventory.py -b --limit k8s-auto-7002
```

## What `down` runs

```bash
ansible-playbook <kubespray>/remove-node.yml ... -e node=k8s-auto-7002 -e skip_confirmation=yes -e reset_nodes=true
ansible-playbook ansible/playbooks/deprovision.yml -i localhost, -e vm_vmid=7002 ...
```

`deprovision.yml` refuses any VM without the `kubemox` tag.

## Playbooks on their own

`provision.yml` takes these variables (see the top of the file for defaults):
`pve_api_host`, `pve_node`, `pve_template_vmid`, `vm_vmid`, `vm_name`, `vm_ip`,
`vm_ipconfig0`, `vm_ssh_public_key`, plus `PVE_TOKEN_ID` / `PVE_TOKEN_SECRET` in the
environment. That makes it easy to call from Semaphore or AWX.
