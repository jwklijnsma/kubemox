import pytest

from kubemox import config


class _Qemu:
    def __init__(self, cfgs, vmid):
        self.config = type("C", (), {"get": lambda _s: cfgs[int(vmid)]})()


class _Node:
    def __init__(self, cfgs):
        self._cfgs = cfgs

    def qemu(self, vmid):
        return _Qemu(self._cfgs, vmid)


class _Nodes:
    def __init__(self, nodes, cfgs):
        self._nodes, self._cfgs = nodes, cfgs

    def __call__(self, name):
        return _Node(self._cfgs)

    def get(self):
        return self._nodes


class FakeAPI:
    """Just enough of proxmoxer.ProxmoxAPI for kubemox.pve."""

    def __init__(self, resources, vm_configs, nodes):
        self.cluster = type("Cl", (), {})()
        self.cluster.resources = type("R", (), {"get": lambda _s, type=None: resources})()
        self.nodes = _Nodes(nodes, vm_configs)


@pytest.fixture
def cfg():
    return config.from_dict({
        "proxmox": {"host": "pve.example", "nodes": ["node01", "node02"], "template": 9000,
                    "vmid_min": 7000, "vmid_max": 7010},
        "vm": {"cores": 4, "memory_mb": 8192, "ssh_public_key": "ssh-ed25519 AAAA test"},
        "network": {"cidr": "192.168.1.0/24", "gateway": "192.168.1.1",
                    "pool_start": "192.168.1.200", "pool_end": "192.168.1.203"},
        "scaling": {"min_nodes": 0, "max_nodes": 3, "pending_grace_seconds": 30,
                    "scale_up_cooldown_seconds": 0, "scale_down_cooldown_seconds": 0,
                    "scale_down_unneeded_seconds": 60},
    })


@pytest.fixture
def fake_api():
    resources = [
        {"type": "qemu", "vmid": 9000, "node": "node01", "template": 1, "name": "tpl"},
        {"type": "qemu", "vmid": 7000, "node": "node01", "status": "running",
         "name": "k8s-auto-7000", "tags": "k8s;kubemox"},
        {"type": "qemu", "vmid": 7001, "node": "node02", "status": "running", "name": "other"},
        {"type": "lxc", "vmid": 100, "node": "node01", "name": "ct", "tags": "kubemox"},
    ]
    vm_configs = {
        7000: {"ipconfig0": "ip=192.168.1.200/24,gw=192.168.1.1"},
        7001: {"ipconfig0": "ip=192.168.1.50/24,gw=192.168.1.1"},
    }
    gib = 2**30
    nodes = [
        {"node": "node01", "status": "online", "maxmem": 64 * gib, "mem": 20 * gib},
        {"node": "node02", "status": "online", "maxmem": 64 * gib, "mem": 40 * gib},
        {"node": "node08", "status": "online", "maxmem": 256 * gib, "mem": 0},
        {"node": "node04", "status": "offline", "maxmem": 64 * gib, "mem": 0},
    ]
    return FakeAPI(resources, vm_configs, nodes)
