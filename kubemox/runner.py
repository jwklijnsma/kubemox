"""Scale operations: provision VM(s) with Ansible, then join/remove with kubespray."""
from __future__ import annotations

import json
import logging
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import ipam
from .config import Config
from .pve import ManagedVM, Proxmox

log = logging.getLogger(__name__)


class ScaleError(RuntimeError):
    pass


@dataclass
class NewNode:
    name: str
    vmid: int
    ip: str
    pve_node: str


class Runner:
    def __init__(self, cfg: Config, pve: Proxmox | None = None):
        self.cfg = cfg
        self.pve = pve or Proxmox(cfg)

    # ---- helpers -----------------------------------------------------------
    @property
    def dynamic_inventory(self) -> str:
        return str(Path(self.cfg.playbook_dir) / "inventory" / "kubemox_inventory.py")

    def kubespray_playbook(self, name: str) -> str:
        base = Path(self.cfg.kubespray.dir)
        for p in (base / name, base / "playbooks" / name):
            if p.exists():
                return str(p)
        if self.cfg.scaling.dry_run:
            return str(base / name)
        raise ScaleError(f"kubespray playbook {name} not found in {base}")

    def _env(self, kubespray: bool) -> dict[str, str]:
        env = dict(os.environ)
        env.setdefault("ANSIBLE_HOST_KEY_CHECKING", "False")
        env["ANSIBLE_PRIVATE_KEY_FILE"] = self.cfg.kubespray.ssh_private_key
        env["ANSIBLE_FORCE_COLOR"] = env.get("ANSIBLE_FORCE_COLOR", "0")
        if kubespray:
            cfgfile = Path(self.cfg.kubespray.dir) / "ansible.cfg"
            if cfgfile.exists():
                env["ANSIBLE_CONFIG"] = str(cfgfile)
        else:
            env["ANSIBLE_CONFIG"] = str(Path(self.cfg.playbook_dir) / "ansible.cfg")
        return env

    def _run(self, args: list[str], kubespray: bool) -> None:
        log.info("run: %s", " ".join(args))
        if self.cfg.scaling.dry_run:
            log.warning("dry-run: not executing")
            return
        cwd = self.cfg.kubespray.dir if kubespray else self.cfg.playbook_dir
        res = subprocess.run(args, env=self._env(kubespray), cwd=cwd, check=False)
        if res.returncode != 0:
            raise ScaleError(f"{Path(args[1]).name} failed with exit code {res.returncode}")

    def _local_playbook(self, playbook: str, extra: dict) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(extra, fh)
            varsfile = fh.name
        try:
            self._run([
                "ansible-playbook", str(Path(self.cfg.playbook_dir) / "playbooks" / playbook),
                "-i", "localhost,", "-e", f"@{varsfile}",
            ], kubespray=False)
        finally:
            os.unlink(varsfile)

    def _kubespray(self, playbook: str, limit: str | None = None, extra: dict | None = None) -> None:
        args = [
            "ansible-playbook", self.kubespray_playbook(playbook),
            "-i", self.cfg.kubespray.inventory, "-i", self.dynamic_inventory,
            "-b", "-u", self.cfg.kubespray.ansible_user,
        ]
        if limit:
            args += ["--limit", limit]
        for k, v in (extra or {}).items():
            args += ["-e", f"{k}={v}"]
        args += self.cfg.kubespray.extra_args
        self._run(args, kubespray=True)

    def _vm_vars(self, n: NewNode) -> dict:
        c = self.cfg
        return {
            "pve_api_host": c.proxmox.host,
            "pve_api_port": c.proxmox.port,
            "pve_validate_certs": c.proxmox.verify_ssl,
            "pve_node": n.pve_node,
            "pve_clone_node": c.clone_source_node(n.pve_node),
            "pve_template_vmid": c.template_for(c.clone_source_node(n.pve_node)),
            "pve_storage": c.proxmox.storage,
            "pve_full_clone": c.proxmox.full_clone,
            "pve_bridge": c.proxmox.bridge,
            "pve_vlan": c.proxmox.vlan,
            "pve_pool": c.proxmox.pool,
            "pve_tag": c.proxmox.tag,
            "vm_vmid": n.vmid,
            "vm_name": n.name,
            "vm_ip": n.ip,
            "vm_ipconfig0": ipam.ipconfig0(c.network, n.ip),
            "vm_nameservers": " ".join(c.network.nameservers),
            "vm_searchdomain": c.network.searchdomain,
            "vm_cores": c.vm.cores,
            "vm_memory_mb": c.vm.memory_mb,
            "vm_disk": c.vm.disk,
            "vm_disk_size_gb": c.vm.disk_size_gb,
            "vm_ci_user": c.vm.ci_user,
            "vm_ssh_public_key": c.vm.ssh_public_key,
        }

    # ---- scale up ----------------------------------------------------------
    def plan_nodes(self, count: int) -> list[NewNode]:
        existing = self.pve.managed_vms()
        room = self.cfg.scaling.max_nodes - len(existing)
        if room <= 0:
            raise ScaleError(f"already at max_nodes ({self.cfg.scaling.max_nodes})")
        count = min(count, room)
        used_ips = [v.ip for v in existing]
        used_ids = self.pve.used_vmids()
        placed = list(existing)
        out: list[NewNode] = []
        for _ in range(count):
            vmid = next(i for i in range(self.cfg.proxmox.vmid_min, self.cfg.proxmox.vmid_max + 1)
                        if i not in used_ids)
            ip = ipam.allocate(self.cfg.network, used_ips)
            node = self.pve.pick_node(placed)
            n = NewNode(name=f"{self.cfg.kubespray.node_prefix}-{vmid}", vmid=vmid, ip=ip, pve_node=node)
            out.append(n)
            used_ids.add(vmid)
            used_ips.append(ip)
            placed.append(ManagedVM(vmid, n.name, node, "planned", ip))
        return out

    def scale_up(self, count: int = 1) -> list[NewNode]:
        nodes = self.plan_nodes(count)
        log.info("scale up: %s", ", ".join(f"{n.name}@{n.pve_node} ({n.ip})" for n in nodes))
        provisioned: list[NewNode] = []
        try:
            for n in nodes:
                self._local_playbook("provision.yml", self._vm_vars(n))
                provisioned.append(n)
            # kubespray: refresh facts for every host, then only touch the new ones
            self._kubespray("facts.yml")
            self._kubespray("scale.yml", limit=",".join(n.name for n in provisioned))
        except ScaleError:
            if self.cfg.kubespray.rollback_failed_scale_up:
                log.error("scale up failed, rolling back %d VM(s)", len(provisioned))
                for n in provisioned:
                    self._rollback(n)
            raise
        return nodes

    def _rollback(self, n: NewNode) -> None:
        try:
            self._kubespray("remove-node.yml", extra={
                "node": n.name, "skip_confirmation": "yes", "reset_nodes": "false",
                "allow_ungraceful_removal": "true",
            })
        except ScaleError as exc:
            log.warning("rollback remove-node for %s failed (ok if it never joined): %s", n.name, exc)
        self._deprovision(n.vmid, n.pve_node)

    # ---- scale down --------------------------------------------------------
    def _deprovision(self, vmid: int, pve_node: str) -> None:
        c = self.cfg
        self._local_playbook("deprovision.yml", {
            "pve_api_host": c.proxmox.host, "pve_api_port": c.proxmox.port,
            "pve_validate_certs": c.proxmox.verify_ssl, "pve_node": pve_node,
            "vm_vmid": vmid, "pve_tag": c.proxmox.tag,
        })

    def scale_down(self, name: str, force: bool = False) -> None:
        vm = next((v for v in self.pve.managed_vms() if v.name == name), None)
        if vm is None:
            raise ScaleError(f"{name} is not a kubemox-managed VM; refusing to remove it")
        if not force and len(self.pve.managed_vms()) <= self.cfg.scaling.min_nodes:
            raise ScaleError(f"at min_nodes ({self.cfg.scaling.min_nodes})")
        log.info("scale down: %s (vmid %d on %s)", name, vm.vmid, vm.node)
        # remove-node.yml cordons + drains, removes the node and resets it
        self._kubespray("remove-node.yml", extra={
            "node": name, "skip_confirmation": "yes", "reset_nodes": "true",
            "allow_ungraceful_removal": "false",
        })
        self._deprovision(vm.vmid, vm.node)
