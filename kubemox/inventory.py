"""Ansible dynamic inventory for the autoscaled workers.

It is used *next to* your existing kubespray inventory:

  ansible-playbook -i /etc/kubemox/inventory -i ansible/inventory/kubemox_inventory.py ...

Your static inventory keeps the control plane, etcd and any fixed workers plus
group_vars. This one only adds the kubemox VMs to kube_node, so the merged
inventory is exactly what kubespray needs.
"""
from __future__ import annotations

import json
import sys

from . import MANAGED_LABEL
from .config import Config
from .pve import ManagedVM


def build(cfg: Config, vms: list[ManagedVM]) -> dict:
    hostvars: dict[str, dict] = {}
    hosts: list[str] = []
    labels = {MANAGED_LABEL: "true", **cfg.kubespray.node_labels}
    for vm in vms:
        if not vm.ip:
            continue
        hosts.append(vm.name)
        hostvars[vm.name] = {
            "ansible_host": vm.ip,
            "ip": vm.ip,
            "access_ip": vm.ip,
            "ansible_user": cfg.kubespray.ansible_user,
            "node_labels": labels,
            "kubemox_vmid": vm.vmid,
            "kubemox_pve_node": vm.node,
        }
    return {
        "_meta": {"hostvars": hostvars},
        "all": {"children": ["k8s_cluster", "kubemox"]},
        "k8s_cluster": {"children": ["kube_node"]},
        "kube_node": {"hosts": hosts},
        "kubemox": {"hosts": hosts},
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    from . import config as config_mod
    from .pve import Proxmox

    if "--host" in argv:
        print("{}")
        return 0
    cfg = config_mod.load()
    print(json.dumps(build(cfg, Proxmox(cfg).managed_vms()), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
