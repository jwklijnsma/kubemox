"""Configuration loading.

Config comes from a YAML file (KUBEMOX_CONFIG, default /etc/kubemox/config.yaml).
Secrets come from the environment so they can live in a Kubernetes Secret:
  PVE_TOKEN_ID      e.g. root@pam!kubemox
  PVE_TOKEN_SECRET  the token UUID
"""
from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import DEFAULT_TAG


class ConfigError(ValueError):
    pass


@dataclass
class ProxmoxConfig:
    host: str
    port: int = 8006
    verify_ssl: bool = True
    token_id: str = ""
    token_secret: str = ""
    # Proxmox nodes allowed to host new workers. Empty = all online nodes.
    nodes: list[str] = field(default_factory=list)
    # Template VMID: either one id (template on shared storage) or a map node -> id.
    template: int | dict[str, int] = 9000
    # With one shared template: the node it lives on (clone source). Default = target node.
    template_node: str | None = None
    storage: str = "local-lvm"
    full_clone: bool = True
    bridge: str = "vmbr0"
    vlan: int | None = None
    pool: str | None = None
    vmid_min: int = 7000
    vmid_max: int = 7999
    tag: str = DEFAULT_TAG


@dataclass
class VMSpec:
    cores: int = 4
    memory_mb: int = 8192
    disk: str = "scsi0"
    disk_size_gb: int = 50
    ci_user: str = "ubuntu"
    ssh_public_key: str = ""


@dataclass
class NetworkConfig:
    cidr: str = "192.168.1.0/24"
    gateway: str = "192.168.1.1"
    pool_start: str = "192.168.1.200"
    pool_end: str = "192.168.1.220"
    nameservers: list[str] = field(default_factory=lambda: ["192.168.1.100", "192.168.1.101"])
    searchdomain: str | None = None

    @property
    def prefixlen(self) -> int:
        return ipaddress.ip_network(self.cidr, strict=False).prefixlen


@dataclass
class ScalingConfig:
    min_nodes: int = 0
    max_nodes: int = 5
    max_scale_up_step: int = 2
    pending_grace_seconds: int = 60
    scale_up_cooldown_seconds: int = 300
    scale_down_enabled: bool = True
    scale_down_utilization: float = 0.4
    scale_down_unneeded_seconds: int = 900
    scale_down_cooldown_seconds: int = 600
    poll_seconds: int = 30
    # Only pending pods in these namespaces count. Empty = all namespaces.
    namespaces: list[str] = field(default_factory=list)
    dry_run: bool = False


@dataclass
class KubesprayConfig:
    dir: str = "/opt/kubespray"
    # Your existing kubespray inventory (hosts.yaml + group_vars) for the cluster.
    inventory: str = "/etc/kubemox/inventory"
    ssh_private_key: str = "/etc/kubemox/ssh/id_ed25519"
    ansible_user: str = "ubuntu"
    extra_args: list[str] = field(default_factory=list)
    node_prefix: str = "k8s-auto"
    node_labels: dict[str, str] = field(default_factory=dict)
    # Remove and delete VMs again when kubespray scale.yml fails.
    rollback_failed_scale_up: bool = True


@dataclass
class Config:
    proxmox: ProxmoxConfig
    vm: VMSpec = field(default_factory=VMSpec)
    network: NetworkConfig = field(default_factory=NetworkConfig)
    scaling: ScalingConfig = field(default_factory=ScalingConfig)
    kubespray: KubesprayConfig = field(default_factory=KubesprayConfig)
    # Where this repo's ansible/ folder lives ($KUBEMOX_PLAYBOOK_DIR in the image).
    playbook_dir: str = field(default_factory=lambda: _default_playbook_dir())

    def template_for(self, node: str) -> int:
        tpl = self.proxmox.template
        if isinstance(tpl, dict):
            if node not in tpl:
                raise ConfigError(f"no template VMID configured for Proxmox node {node}")
            return int(tpl[node])
        return int(tpl)

    def clone_source_node(self, target: str) -> str:
        """Node to run the clone on (the one holding the template)."""
        if isinstance(self.proxmox.template, dict):
            return target
        return self.proxmox.template_node or target


def _default_playbook_dir() -> str:
    env = os.environ.get("KUBEMOX_PLAYBOOK_DIR")
    if env:
        return env
    repo = Path(__file__).resolve().parent.parent / "ansible" / "playbooks" / "provision.yml"
    if repo.exists():  # running from a git checkout
        return str(repo.parent.parent)
    return str(Path.cwd() / "ansible")


def _build(cls, data: dict[str, Any] | None):
    data = dict(data or {})
    known = {f for f in cls.__dataclass_fields__}
    unknown = set(data) - known
    if unknown:
        raise ConfigError(f"unknown keys for {cls.__name__}: {', '.join(sorted(unknown))}")
    return cls(**data)


def load(path: str | None = None) -> Config:
    path = path or os.environ.get("KUBEMOX_CONFIG", "/etc/kubemox/config.yaml")
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    return from_dict(raw)


def from_dict(raw: dict[str, Any]) -> Config:
    pve_raw = dict(raw.get("proxmox") or {})
    if "host" not in pve_raw:
        raise ConfigError("proxmox.host is required")
    pve = _build(ProxmoxConfig, pve_raw)
    pve.token_id = os.environ.get("PVE_TOKEN_ID", pve.token_id)
    pve.token_secret = os.environ.get("PVE_TOKEN_SECRET", pve.token_secret)

    cfg = Config(
        proxmox=pve,
        vm=_build(VMSpec, raw.get("vm")),
        network=_build(NetworkConfig, raw.get("network")),
        scaling=_build(ScalingConfig, raw.get("scaling")),
        kubespray=_build(KubesprayConfig, raw.get("kubespray")),
    )
    if raw.get("playbook_dir"):
        cfg.playbook_dir = raw["playbook_dir"]
    if os.environ.get("KUBEMOX_DRY_RUN", "").lower() in ("1", "true", "yes"):
        cfg.scaling.dry_run = True
    if not cfg.vm.ssh_public_key:
        pub = Path(cfg.kubespray.ssh_private_key + ".pub")
        if pub.exists():
            cfg.vm.ssh_public_key = pub.read_text(encoding="utf-8").strip()
    _validate(cfg)
    return cfg


def _validate(cfg: Config) -> None:
    net = ipaddress.ip_network(cfg.network.cidr, strict=False)
    start = ipaddress.ip_address(cfg.network.pool_start)
    end = ipaddress.ip_address(cfg.network.pool_end)
    if start not in net or end not in net or start > end:
        raise ConfigError("network.pool_start/pool_end must be inside network.cidr and ordered")
    s = cfg.scaling
    if s.min_nodes < 0 or s.max_nodes < s.min_nodes:
        raise ConfigError("scaling: need 0 <= min_nodes <= max_nodes")
    if s.max_scale_up_step < 1:
        raise ConfigError("scaling.max_scale_up_step must be >= 1")
    if cfg.proxmox.vmid_min > cfg.proxmox.vmid_max:
        raise ConfigError("proxmox.vmid_min must be <= vmid_max")
    if not 0 < s.scale_down_utilization < 1:
        raise ConfigError("scaling.scale_down_utilization must be between 0 and 1")
