import pytest

from kubemox import MANAGED_LABEL, config, inventory, ipam
from kubemox.pve import Proxmox, parse_ipconfig
from kubemox.runner import Runner, ScaleError


def test_parse_ipconfig():
    assert parse_ipconfig("ip=192.168.1.5/24,gw=192.168.1.1") == "192.168.1.5"
    assert parse_ipconfig("gw=192.168.1.1,ip=192.168.1.6/24") == "192.168.1.6"
    assert parse_ipconfig("ip=dhcp") is None
    assert parse_ipconfig(None) is None


def test_managed_vms_only_tagged_qemu(cfg, fake_api):
    vms = Proxmox(cfg, api=fake_api).managed_vms()
    assert [(v.vmid, v.ip) for v in vms] == [(7000, "192.168.1.200")]


def test_pick_node_spreads_and_respects_allowlist(cfg, fake_api):
    pve = Proxmox(cfg, api=fake_api)
    # node01 already has one kubemox VM -> node02 (node08 is not allowed)
    assert pve.pick_node(pve.managed_vms()) == "node02"
    cfg.proxmox.nodes = []
    assert pve.pick_node(pve.managed_vms()) == "node08"


def test_ipam(cfg):
    assert ipam.allocate(cfg.network, ["192.168.1.200", None]) == "192.168.1.201"
    assert ipam.ipconfig0(cfg.network, "192.168.1.201") == "ip=192.168.1.201/24,gw=192.168.1.1"
    with pytest.raises(RuntimeError):
        ipam.allocate(cfg.network, [f"192.168.1.{i}" for i in range(200, 204)])


def test_inventory_shape(cfg, fake_api):
    inv = inventory.build(cfg, Proxmox(cfg, api=fake_api).managed_vms())
    assert inv["kube_node"]["hosts"] == ["k8s-auto-7000"]
    hv = inv["_meta"]["hostvars"]["k8s-auto-7000"]
    assert hv["ansible_host"] == "192.168.1.200"
    assert hv["node_labels"][MANAGED_LABEL] == "true"


def test_plan_nodes_respects_max_and_unique_ids(cfg, fake_api):
    r = Runner(cfg, Proxmox(cfg, api=fake_api))
    plan = r.plan_nodes(5)  # max_nodes 3, one exists -> 2
    assert [(n.vmid, n.ip) for n in plan] == [(7002, "192.168.1.201"), (7003, "192.168.1.202")]
    assert {n.pve_node for n in plan} == {"node01", "node02"}
    assert plan[0].name == "k8s-auto-7002"


def test_scale_down_refuses_unmanaged(cfg, fake_api):
    r = Runner(cfg, Proxmox(cfg, api=fake_api))
    with pytest.raises(ScaleError):
        r.scale_down("other")


def test_dry_run_scale_up_and_down(cfg, fake_api, caplog):
    cfg.scaling.dry_run = True
    r = Runner(cfg, Proxmox(cfg, api=fake_api))
    caplog.set_level("INFO")
    nodes = r.scale_up(1)
    assert nodes[0].name == "k8s-auto-7002"
    r.scale_down("k8s-auto-7000", force=True)
    text = caplog.text
    assert "provision.yml" in text and "--limit k8s-auto-7002" in text
    assert "remove-node.yml" in text and "node=k8s-auto-7000" in text and "deprovision.yml" in text


def test_config_validation():
    with pytest.raises(config.ConfigError):
        config.from_dict({"proxmox": {"host": "x"}, "network": {"pool_start": "10.9.0.1"}})
    with pytest.raises(config.ConfigError):
        config.from_dict({"proxmox": {"host": "x", "bogus": 1}})


def test_template_per_node(cfg):
    cfg.proxmox.template = {"node01": 9001}
    assert cfg.template_for("node01") == 9001
    assert cfg.clone_source_node("node01") == "node01"
    with pytest.raises(config.ConfigError):
        cfg.template_for("node02")
