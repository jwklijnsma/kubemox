"""Thin Proxmox VE API wrapper (proxmoxer + API token)."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from .config import Config

log = logging.getLogger(__name__)

_IP_RE = re.compile(r"(?:^|,)ip=([0-9.]+)/\d+")


@dataclass
class ManagedVM:
    vmid: int
    name: str
    node: str
    status: str
    ip: str | None

    @property
    def running(self) -> bool:
        return self.status == "running"


def parse_ipconfig(value: str | None) -> str | None:
    """'ip=192.168.1.201/24,gw=192.168.1.1' -> '192.168.1.201'"""
    if not value:
        return None
    m = _IP_RE.search(value)
    return m.group(1) if m else None


class Proxmox:
    def __init__(self, cfg: Config, api=None):
        self.cfg = cfg
        if api is None:
            from proxmoxer import ProxmoxAPI  # imported lazily for tests

            p = cfg.proxmox
            if "!" not in p.token_id or not p.token_secret:
                raise RuntimeError("PVE_TOKEN_ID (user@realm!name) and PVE_TOKEN_SECRET must be set")
            user, token_name = p.token_id.split("!", 1)
            api = ProxmoxAPI(
                p.host, port=p.port, user=user, token_name=token_name,
                token_value=p.token_secret, verify_ssl=p.verify_ssl, timeout=30,
            )
        self.api = api

    # ---- inventory ---------------------------------------------------------
    def managed_vms(self) -> list[ManagedVM]:
        tag = self.cfg.proxmox.tag
        out: list[ManagedVM] = []
        for res in self.api.cluster.resources.get(type="vm"):
            if res.get("type") != "qemu" or res.get("template"):
                continue
            tags = (res.get("tags") or "").replace(",", ";").split(";")
            if tag not in tags:
                continue
            vmcfg = self.api.nodes(res["node"]).qemu(res["vmid"]).config.get()
            out.append(ManagedVM(
                vmid=int(res["vmid"]), name=res.get("name") or vmcfg.get("name", ""),
                node=res["node"], status=res.get("status", "unknown"),
                ip=parse_ipconfig(vmcfg.get("ipconfig0")),
            ))
        return sorted(out, key=lambda v: v.vmid)

    def used_vmids(self) -> set[int]:
        return {int(r["vmid"]) for r in self.api.cluster.resources.get(type="vm")}

    def next_vmid(self) -> int:
        used = self.used_vmids()
        for vmid in range(self.cfg.proxmox.vmid_min, self.cfg.proxmox.vmid_max + 1):
            if vmid not in used:
                return vmid
        raise RuntimeError("no free VMID left in proxmox.vmid_min..vmid_max")

    # ---- placement ---------------------------------------------------------
    def pick_node(self, existing: list[ManagedVM]) -> str:
        """Online node with the fewest kubemox VMs, then the most free memory."""
        allowed = set(self.cfg.proxmox.nodes)
        need = self.cfg.vm.memory_mb * 1024 * 1024
        counts: dict[str, int] = {}
        for vm in existing:
            counts[vm.node] = counts.get(vm.node, 0) + 1
        candidates = []
        for n in self.api.nodes.get():
            name = n["node"]
            if n.get("status") != "online" or (allowed and name not in allowed):
                continue
            free = int(n.get("maxmem", 0)) - int(n.get("mem", 0))
            if free < need:
                log.info("node %s skipped: %d MiB free < %d MiB needed",
                         name, free // 2**20, self.cfg.vm.memory_mb)
                continue
            candidates.append((counts.get(name, 0), -free, name))
        if not candidates:
            raise RuntimeError("no online Proxmox node with enough free memory")
        return min(candidates)[2]
